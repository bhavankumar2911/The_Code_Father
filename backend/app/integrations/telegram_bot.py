"""Telegram bot process (incoming messages). Owner: P2 (Team A).

Run:  cd backend && python -m app.integrations.telegram_bot
Talks to the API over HTTP, like any other client.

- /start stores the chat id in settings.nudge.telegram_chat_id (so the daily nudge can reach the owner).
  Only the first chat is linked; photos and ✅ from any other chat are refused.
- A photo is uploaded to /media, triggers POST /suggestions, and the top suggestion comes back as a
  preview with a ✅ button plus a link to the web app for the others.
- ✅ calls POST /posts for that suggestion on the platforms from /settings and reports the real
  outcome per platform: published, dry run (not public) or failed.
"""

import logging

import httpx
from pydantic import ValidationError
from telegram import Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from app.config import get_config
from app.integrations.telegram_notify import POST_CALLBACK_PREFIX, TelegramSendError, send_preview
from app.schemas import Post, SuggestionBatch

API = "http://localhost:8000"
PLATFORM_DE = {"instagram": "Instagram", "facebook": "Facebook"}
API_DOWN = "Ich erreiche gerade den Server nicht. Bitte versuch es gleich nochmal."
NOT_OWNER = "Dieser Bot ist mit einem anderen Café-Konto verbunden."
NOT_LINKED = "Bitte schick mir zuerst /start, damit ich weiß, dass du das Café bist."
log = logging.getLogger("telegram_bot")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    try:
        async with httpx.AsyncClient(timeout=10) as http:
            got = await http.get(f"{API}/settings")
            got.raise_for_status()
            settings = got.json()
            linked = settings["nudge"].get("telegram_chat_id")
            if linked not in (None, chat_id):
                log.warning("/start from chat %s refused, bot is linked to another chat", chat_id)
                await update.message.reply_text(NOT_OWNER)
                return
            settings["nudge"]["telegram_chat_id"] = chat_id
            (await http.put(f"{API}/settings", json=settings)).raise_for_status()
    except (httpx.HTTPError, ValueError, KeyError):
        log.exception("/start could not save chat id")
        await update.message.reply_text(API_DOWN)
        return
    await update.message.reply_text(
        "Hallo! Ich erinnere dich ab jetzt an deine Posts. Schick mir einfach ein Foto, wenn du etwas Neues hast."
    )


async def owner_refusal(chat_id: int) -> str | None:
    """None if `chat_id` is the chat linked via /start, else the German reason to refuse."""
    async with httpx.AsyncClient(timeout=10) as http:
        r = await http.get(f"{API}/settings")
        r.raise_for_status()
    linked = r.json()["nudge"].get("telegram_chat_id")
    if linked is None:
        return NOT_LINKED
    return None if linked == chat_id else NOT_OWNER


async def photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        refusal = await owner_refusal(update.effective_chat.id)
    except (httpx.HTTPError, ValueError, KeyError):
        await update.message.reply_text(API_DOWN)
        return
    if refusal:
        await update.message.reply_text(refusal)
        return
    await update.message.reply_text("Danke! Ich schreibe dir ein paar Vorschläge, einen Moment …")
    file = await update.message.photo[-1].get_file()
    data = bytes(await file.download_as_bytearray())
    try:
        async with httpx.AsyncClient(timeout=120) as http:
            up = await http.post(
                f"{API}/media",
                files={"files": ("telegram.jpg", data, "image/jpeg")},
                data={"source": "telegram"},
            )
            up.raise_for_status()
            photo_ids = [m["id"] for m in up.json()]
            res = await http.post(f"{API}/suggestions", json={"photo_ids": photo_ids})
            res.raise_for_status()
        batch = SuggestionBatch.model_validate(res.json())
    except (httpx.HTTPError, ValidationError):
        log.exception("Photo intake failed")
        await update.message.reply_text(API_DOWN)
        return

    if not batch.suggestions:
        await update.message.reply_text("Ich habe leider keine Vorschläge bekommen. Schau bitte in die App.")
        return
    try:
        await send_preview(update.effective_chat.id, batch.suggestions[0], len(batch.suggestions), API)
    except TelegramSendError as e:
        log.error("Preview failed: %s", e)
        await update.message.reply_text(
            f"Ich habe {len(batch.suggestions)} Vorschläge vorbereitet, konnte die Vorschau aber nicht senden. "
            f"Schau sie dir in der App an: {get_config().frontend_origin}"
        )


def outcome_text(posts: list[Post]) -> str:
    lines = []
    for p in posts:
        name = PLATFORM_DE.get(p.platform, p.platform)
        if p.status == "published":
            lines.append(f"✅ {name}: veröffentlicht" + (f" ({p.permalink})" if p.permalink else ""))
        elif p.status == "dry_run":
            lines.append(f"🧪 {name}: Testmodus, NICHT öffentlich gepostet")
        elif p.status == "failed":
            lines.append(f"❌ {name}: fehlgeschlagen ({p.error or 'unbekannter Fehler'})")
        else:
            lines.append(f"⏳ {name}: {p.status}")
    return "\n".join(lines) or "Es wurde nichts gepostet."


async def approve(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    suggestion_id = query.data.removeprefix(POST_CALLBACK_PREFIX)
    try:
        refusal = await owner_refusal(update.effective_chat.id)
    except (httpx.HTTPError, ValueError, KeyError):
        await query.answer(API_DOWN, show_alert=True)
        return
    if refusal:
        await query.answer(refusal, show_alert=True)
        return
    await query.answer("Wird gepostet …")
    # Remove the button first so a double tap can't post twice.
    await query.edit_message_reply_markup(reply_markup=None)
    try:
        async with httpx.AsyncClient(timeout=120) as http:
            got = await http.get(f"{API}/settings")
            got.raise_for_status()
            settings = got.json()
            res = await http.post(
                f"{API}/posts", json={"suggestion_ids": [suggestion_id], "platforms": settings["platforms"]}
            )
            res.raise_for_status()
        posts = [Post.model_validate(p) for p in res.json()]
    except httpx.ConnectError:
        # The request never reached the API, so nothing can have been published.
        log.exception("Posting %s: API not reachable", suggestion_id)
        await query.message.reply_text("Posten hat nicht geklappt, es wurde nichts veröffentlicht. " + API_DOWN)
        return
    except (httpx.HTTPError, ValidationError, ValueError, KeyError):
        # The request may have reached the API (and Meta) before it failed: outcome unknown.
        log.exception("Posting %s: outcome unknown", suggestion_id)
        await query.message.reply_text(
            "Beim Posten ist ein Fehler aufgetreten. Ob gepostet wurde, ist unklar. "
            f"Bitte prüf die Beiträge in der App: {get_config().frontend_origin}/beitraege"
        )
        return
    await query.message.reply_text(outcome_text(posts))


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # URLs contain the bot token
    token = get_config().telegram_bot_token
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN is not set in .env")
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.PHOTO, photo))
    app.add_handler(CallbackQueryHandler(approve, pattern=f"^{POST_CALLBACK_PREFIX}"))
    app.run_polling()


if __name__ == "__main__":
    main()
