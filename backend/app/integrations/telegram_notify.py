"""Outgoing Telegram messages, called by the backend scheduler. Owner: P2 (Team A).

Plain Bot API calls over httpx, so the API process does not need the bot process running.
"""

import httpx

from app.config import get_config
from app.schemas import Settings


class TelegramNotConfigured(RuntimeError):
    pass


async def send_message(chat_id: int, text: str) -> None:
    token = get_config().telegram_bot_token
    if not token:
        raise TelegramNotConfigured("TELEGRAM_BOT_TOKEN is not set.")
    async with httpx.AsyncClient(timeout=10) as http:
        r = await http.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text},
        )
        r.raise_for_status()


async def send_nudge(settings: Settings) -> None:
    chat_id = settings.nudge.telegram_chat_id
    if chat_id is None:
        raise TelegramNotConfigured("No telegram_chat_id yet. The owner must send /start to the bot.")
    await send_message(chat_id, settings.nudge.message)
