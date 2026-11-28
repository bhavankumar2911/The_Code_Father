"""Guard for the guard in conftest.py. Owner: P1.

If these stop passing, tests can reach the internet or read real keys again.
"""

import socket

import pytest

from tests.conftest import SECRET_ENV, NetworkBlocked


def test_network_is_blocked_in_tests():
    with pytest.raises(NetworkBlocked):
        socket.getaddrinfo("api.anthropic.com", 443)
    with pytest.raises(NetworkBlocked):
        socket.create_connection(("93.184.216.34", 443), timeout=1)


def test_loopback_still_works():
    assert socket.getaddrinfo("localhost", 80)


def test_keys_are_blank_in_tests():
    from app.config import get_config

    cfg = get_config()
    for name in SECRET_ENV:
        assert getattr(cfg, name.lower(), "") == "", f"{name} is set during tests"
    assert cfg.meta_dry_run is True
