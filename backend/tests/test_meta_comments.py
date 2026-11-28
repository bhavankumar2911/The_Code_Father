"""/comments and /posts against a fake Graph API (no network, no token). Owner: P6."""

import logging
import subprocess
import sys

import httpx
import pytest
from fastapi.testclient import TestClient

from app import db
from app.config import BACKEND_DIR, get_config
from app.integrations import meta
from app.llm import generator
from app.schemas import Post

SECRET = "secret-token-value"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path / "media"))
    monkeypatch.setenv("META_DRY_RUN", "false")
    monkeypatch.setenv("META_GRAPH_VERSION", "v1.0")
    monkeypatch.setenv("META_PAGE_ID", "page1")
    monkeypatch.setenv("META_IG_USER_ID", "ig1")
    monkeypatch.setenv("META_PAGE_ACCESS_TOKEN", SECRET)
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://tunnel.test")
    get_config.cache_clear()
    from app.main import app

    with TestClient(app) as c:
        db.save_post(Post(id="p1", suggestion_id="s1", platform="instagram", status="published", meta_post_id="m1"))
        yield c
    get_config.cache_clear()


def _fake_graph(monkeypatch, routes: dict, calls: list):
    real_client = httpx.AsyncClient

    def handler(request: httpx.Request) -> httpx.Response:
        key = (request.method, request.url.path.split("/", 2)[2])
        calls.append(key)
        status, body = routes[key]
        return httpx.Response(status, json=body)

    monkeypatch.setattr(
        meta.httpx, "AsyncClient",
        lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw),
    )


COMMENTS = {("GET", "m1/comments"): (200, {"data": [
    {"id": "k1", "text": "Schön!", "username": "lena", "timestamp": "2026-11-28T10:00:00+0000"}]})}


def test_comments_are_fetched_drafted_and_not_duplicated(client, monkeypatch):
    async def fake_draft(text, caption):
        return "Danke dir!"

    monkeypatch.setattr(generator, "draft_comment_reply", fake_draft)
    _fake_graph(monkeypatch, COMMENTS, [])
    first = client.get("/comments").json()
    assert [(c["id"], c["drafted_reply"], c["replied"]) for c in first] == [("k1", "Danke dir!", False)]
    assert len(client.get("/comments").json()) == 1


def test_reply_is_sent_once(client, monkeypatch):
    calls: list = []
    monkeypatch.setattr(generator, "draft_comment_reply", lambda *a: _async("Danke!"))
    _fake_graph(monkeypatch, {**COMMENTS, ("POST", "k1/replies"): (200, {"id": "r1"})}, calls)
    client.get("/comments")
    ok = client.post("/comments/k1/reply", json={"text": "Danke!"})
    assert ok.status_code == 200 and ok.json()["replied"] is True
    again = client.post("/comments/k1/reply", json={"text": "Danke!"})
    assert again.status_code == 409
    assert calls.count(("POST", "k1/replies")) == 1


def test_meta_error_on_reply_is_a_502(client, monkeypatch):
    monkeypatch.setattr(generator, "draft_comment_reply", lambda *a: _async("Danke!"))
    _fake_graph(monkeypatch, {**COMMENTS, ("POST", "k1/replies"): (400, {"error": {"message": "No permission"}})}, [])
    client.get("/comments")
    r = client.post("/comments/k1/reply", json={"text": "Danke!"})
    assert r.status_code == 502 and "No permission" in r.json()["detail"] and SECRET not in r.text


def test_dry_run_never_calls_meta(client, monkeypatch):
    monkeypatch.setenv("META_DRY_RUN", "true")
    get_config.cache_clear()
    calls: list = []
    _fake_graph(monkeypatch, {}, calls)
    assert client.get("/comments").json()[0]["id"] == "fixture-comment-1"
    assert calls == []


def test_meta_silences_httpx_request_logging():
    """Graph GET URLs carry the token, so importing meta alone must keep httpx quiet.

    Run in a fresh process: other modules (telegram_notify) also silence httpx, which would hide a regression.
    """
    code = "import logging; from app.integrations import meta; print(logging.getLogger('httpx').level)"
    out = subprocess.run([sys.executable, "-c", code], cwd=BACKEND_DIR, capture_output=True, text=True, check=True)
    assert int(out.stdout.strip()) >= logging.WARNING


def test_error_texts_do_not_contain_the_token(client, monkeypatch):
    monkeypatch.setattr(generator, "draft_comment_reply", lambda *a: _async("Danke!"))
    _fake_graph(monkeypatch, {**COMMENTS, ("POST", "k1/replies"): (400, {"error": {"message": "Nope"}})}, [])
    client.get("/comments")
    assert SECRET not in client.post("/comments/k1/reply", json={"text": "Danke!"}).text


async def _async(value):
    return value
