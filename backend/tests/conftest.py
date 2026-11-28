"""Shared test setup. Owner: P1.

Tests must run on a clean machine (CI has no .env) and must never spend money or depend
on the internet. So for every test:

- API keys and tokens are blanked, even if a filled .env exists on the developer's machine.
- Real network access is refused. Only loopback is allowed (the event loop needs it).

A context source that tries to go online then fails fast and serves its fixture marked
"degraded", which is exactly the fallback path. A test that wants "live" behaviour fakes
the call itself, as the source tests do with monkeypatch or httpx.MockTransport.
"""

import socket

import pytest

SECRET_ENV = [
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
    "GEMINI_API_KEY",
    "TAVILY_API_KEY",
    "TELEGRAM_BOT_TOKEN",
    "META_PAGE_ACCESS_TOKEN",
]
LOOPBACK = {"localhost", "127.0.0.1", "::1"}


class NetworkBlocked(OSError):
    pass


def _is_loopback(host) -> bool:
    if isinstance(host, bytes):
        host = host.decode()
    return host is None or host in LOOPBACK


@pytest.fixture(autouse=True)
def offline_and_keyless(monkeypatch):
    from app.config import get_config

    for name in SECRET_ENV:
        monkeypatch.setenv(name, "")  # an empty value in the environment wins over .env
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    monkeypatch.setenv("META_DRY_RUN", "true")

    real_getaddrinfo = socket.getaddrinfo
    real_connect = socket.socket.connect

    def getaddrinfo(host, *args, **kwargs):
        if not _is_loopback(host):
            raise NetworkBlocked(f"Tests are offline: refused to look up {host!r}.")
        return real_getaddrinfo(host, *args, **kwargs)

    def connect(self, address):
        if isinstance(address, tuple) and not _is_loopback(address[0]):
            raise NetworkBlocked(f"Tests are offline: refused to connect to {address[0]!r}.")
        return real_connect(self, address)

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(socket.socket, "connect", connect)

    get_config.cache_clear()
    yield
    get_config.cache_clear()

