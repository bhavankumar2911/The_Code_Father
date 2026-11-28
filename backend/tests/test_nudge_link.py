"""The Telegram nudge carries the app link (P2 area, added on request). Telegram itself is faked."""

import asyncio

import pytest

from app.config import get_config
from app.integrations import telegram_notify
from app.schemas import Settings


@pytest.fixture(autouse=True)
def origin(monkeypatch):
    monkeypatch.setenv("FRONTEND_ORIGIN", "http://localhost:3000")
    get_config.cache_clear()
    yield
    get_config.cache_clear()


def settings(message="Neuer Kuchen heute? Schick mir ein Foto."):
    s = Settings()
    s.nudge.telegram_chat_id = 42
    s.nudge.message = message
    return s


def capture(monkeypatch):
    sent = []

    async def send_message(chat_id, text, reply_markup=None):
        sent.append((chat_id, text))

    monkeypatch.setattr(telegram_notify, "send_message", send_message)
    return sent


def test_nudge_appends_the_app_link(monkeypatch):
    sent = capture(monkeypatch)
    asyncio.run(telegram_notify.send_nudge(settings()))
    assert sent == [(42, "Neuer Kuchen heute? Schick mir ein Foto.\n\nZur App: http://localhost:3000")]


def test_link_is_not_added_twice(monkeypatch):
    sent = capture(monkeypatch)
    asyncio.run(telegram_notify.send_nudge(settings("Foto schicken: http://localhost:3000")))
    assert sent[0][1].count("http://localhost:3000") == 1


def test_link_follows_frontend_origin(monkeypatch):
    monkeypatch.setenv("FRONTEND_ORIGIN", "https://cafe.example.test")
    get_config.cache_clear()
    sent = capture(monkeypatch)
    asyncio.run(telegram_notify.send_nudge(settings()))
    assert sent[0][1].endswith("Zur App: https://cafe.example.test")
