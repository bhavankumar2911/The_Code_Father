"""Telegram bot process (incoming messages). Owner: P2 (Team A).

Run:  cd backend && python -m app.integrations.telegram_bot
Talks to the API over HTTP, like any other client.

Built: /start stores the chat id; a photo is uploaded to /media and triggers /suggestions.
Phase 2 (P2): send a preview of the top suggestion with inline ✅ buttons and a link to the web app.
"""

import logging

import httpx
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from app.config import get_config

API = "http://localhost:8000"
log = logging.getLogger("telegram_bot")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    async with httpx.AsyncClient(timeout=10) as http:
        settings = (await http.get(f"{API}/settings")).json()
        settings["nudge"]["telegram_chat_id"] = chat_id
        (await http.put(f"{API}/settings", json=settings)).raise_for_status()
    await update.message.reply_text(
        "Hallo! Ich erinnere dich ab jetzt an deine Posts. Schick mir einfach ein Foto, wenn du etwas Neues hast."
    )


async def photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    file = await update.message.photo[-1].get_file()
    data = bytes(await file.download_as_bytearray())
    async with httpx.AsyncClient(timeout=120) as http:
        up = await http.post(
            f"{API}/media",
            files={"files": ("telegram.jpg", data, "image/jpeg")},
            data={"source": "telegram"},
        )
        up.raise_for_status()
        photo_ids = [m["id"] for m in up.json()]
        batch = await http.post(f"{API}/suggestions", json={"photo_ids": photo_ids})
        batch.raise_for_status()
    count = len(batch.json()["suggestions"])
    await update.message.reply_text(f"Danke! Ich habe {count} Vorschläge vorbereitet. Schau sie dir in der App an.")


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    token = get_config().telegram_bot_token
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN is not set in .env")
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.PHOTO, photo))
    app.run_polling()


if __name__ == "__main__":
    main()
