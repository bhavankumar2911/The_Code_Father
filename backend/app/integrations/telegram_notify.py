"""Outgoing Telegram messages, called by the backend scheduler and the bot. Owner: P2 (Team A).

Plain Bot API calls over httpx, so the API process does not need the bot process running.

- send_message(): plain text.
- send_nudge(): the daily reminder from settings.nudge, followed by a link to the web app.
- send_preview(): one suggestion as photo + caption with a ✅ button (callback "post:<id>",
  handled by telegram_bot.py) and a link to the web app for all suggestions.
"""

import json
import logging

import httpx

from app.config import get_config
from app.schemas import Settings, Suggestion

log = logging.getLogger("telegram_notify")
# Bot API URLs contain the token (/bot<TOKEN>/...). httpx logs every URL at INFO,
# so keep httpx at WARNING in every process that imports this module (API and bot).
logging.getLogger("httpx").setLevel(logging.WARNING)

PHOTO_CAPTION_LIMIT = 1024  # Telegram limit for photo captions
POST_CALLBACK_PREFIX = "post:"


class TelegramNotConfigured(RuntimeError):
    pass


class TelegramSendError(RuntimeError):
    """A Bot API call failed. The message never contains the URL, which holds the token."""


async def _post(http: httpx.AsyncClient, method: str, **kwargs) -> None:
    try:
        r = await http.post(_bot_url(method), **kwargs)
        r.raise_for_status()
    except httpx.HTTPStatusError as e:
        try:
            detail = e.response.json().get("description", "")
        except ValueError:
            detail = ""
        # `from None`: the original exception's message includes the URL with the token.
        raise TelegramSendError(f"Telegram {method} failed: HTTP {e.response.status_code} {detail}".strip()) from None
    except httpx.HTTPError as e:
        raise TelegramSendError(f"Telegram {method} failed: {type(e).__name__}") from None


def _bot_url(method: str) -> str:
    token = get_config().telegram_bot_token
    if not token:
        raise TelegramNotConfigured("TELEGRAM_BOT_TOKEN is not set.")
    return f"https://api.telegram.org/bot{token}/{method}"


async def send_message(chat_id: int, text: str, reply_markup: dict | None = None) -> None:
    payload: dict = {"chat_id": chat_id, "text": text}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    async with httpx.AsyncClient(timeout=10) as http:
        await _post(http, "sendMessage", json=payload)


async def send_nudge(settings: Settings) -> None:
    chat_id = settings.nudge.telegram_chat_id
    if chat_id is None:
        raise TelegramNotConfigured("No telegram_chat_id yet. The owner must send /start to the bot.")
    await send_message(chat_id, nudge_text(settings.nudge.message))


def nudge_text(message: str) -> str:
    """The nudge message plus a link to the web app (FRONTEND_ORIGIN, localhost by default)."""
    link = get_config().frontend_origin
    return message if link in message else f"{message}\n\nZur App: {link}"


def preview_text(suggestion: Suggestion, total: int, web_app_url: str) -> str:
    hashtags = " ".join(suggestion.hashtags)
    footer = (
        f"\n\nVorschlag 1 von {total}. Alle ansehen und bearbeiten: {web_app_url}"
        if total > 1
        else f"\n\nBearbeiten in der App: {web_app_url}"
    )
    body = f"💡 {suggestion.idea}\n\n{suggestion.caption_de}\n\n{hashtags}"
    room = PHOTO_CAPTION_LIMIT - len(footer)
    if len(body) > room:
        body = body[: room - 1].rstrip() + "…"
    return body + footer


def preview_keyboard(suggestion: Suggestion) -> dict:
    return {"inline_keyboard": [[{"text": "✅ Jetzt posten", "callback_data": POST_CALLBACK_PREFIX + suggestion.id}]]}


async def send_preview(chat_id: int, suggestion: Suggestion, total: int, api_base: str) -> None:
    """Send `suggestion` as a photo preview. Falls back to text if the image can't be loaded."""
    text = preview_text(suggestion, total, get_config().frontend_origin)
    keyboard = preview_keyboard(suggestion)
    image_url = suggestion.image_url if suggestion.image_url.startswith("http") else api_base + suggestion.image_url

    async with httpx.AsyncClient(timeout=30) as http:
        try:
            img = await http.get(image_url)
            img.raise_for_status()
        except httpx.HTTPError:
            log.warning("Preview image %s not available, sending text only", image_url)
            await send_message(chat_id, text, keyboard)
            return
        await _post(
            http,
            "sendPhoto",
            data={"chat_id": str(chat_id), "caption": text, "reply_markup": json.dumps(keyboard)},
            files={"photo": ("preview.jpg", img.content, img.headers.get("content-type", "image/jpeg"))},
        )
