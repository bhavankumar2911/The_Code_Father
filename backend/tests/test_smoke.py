"""Every endpoint answers with schema-valid data (Gate G0). Owner: P1."""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path / "media"))
    monkeypatch.setenv("META_DRY_RUN", "true")
    from app.config import get_config

    get_config.cache_clear()
    from app.main import app

    with TestClient(app) as c:
        yield c
    get_config.cache_clear()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_settings_roundtrip(client):
    s = client.get("/settings").json()
    assert s["suggestion_count"] == 3
    s["suggestion_count"] = 2
    s["posting_days"] = ["mon", "fri"]
    assert client.put("/settings", json=s).json()["suggestion_count"] == 2
    assert client.get("/settings").json()["posting_days"] == ["mon", "fri"]


@pytest.mark.parametrize("name", ["calendar", "news", "sales", "menu", "trends"])
def test_context_component(client, name):
    r = client.get(f"/context/{name}", params={"date": "2026-11-28"}).json()
    assert r["source"] == name
    assert r["status"] in ("ok", "degraded")
    assert r["items"]


def test_context_aggregates_all_sources(client):
    r = client.get("/context", params={"date": "2026-11-28"}).json()
    assert set(r["components"]) == {"calendar", "news", "sales", "menu", "trends"}
    assert r["cafe"]["name"]


def test_suggestions_count_follows_settings_and_revise_and_post(client):
    s = client.get("/settings").json()
    s["suggestion_count"] = 2
    client.put("/settings", json=s)
    batch = client.get("/suggestions", params={"date": "2026-11-28"}).json()
    assert len(batch["suggestions"]) == 2

    first = batch["suggestions"][0]
    revised = client.post(f"/suggestions/{first['id']}/revise", json={"instruction": "wärmer"}).json()
    assert revised["version"] == 2 and revised["parent_id"] == first["id"]

    again = client.get("/suggestions", params={"date": "2026-11-28"}).json()
    ids = [x["id"] for x in again["suggestions"]]
    assert revised["id"] in ids and first["id"] not in ids

    posts = client.post(
        "/posts", json={"suggestion_ids": ids, "platforms": ["instagram", "facebook"]}
    ).json()
    assert len(posts) == 4 and all(p["status"] == "dry_run" for p in posts)
    assert len(client.get("/posts").json()) == 4


def test_scheduled_posts_not_faked(client):
    batch = client.get("/suggestions", params={"date": "2026-11-28"}).json()
    r = client.post(
        "/posts",
        json={
            "suggestion_ids": [batch["suggestions"][0]["id"]],
            "platforms": ["instagram"],
            "schedule_at": "2026-11-29T10:00:00+01:00",
        },
    )
    assert r.status_code == 501


def test_media_upload(client):
    r = client.post("/media", files={"files": ("cake.jpg", b"\xff\xd8\xff", "image/jpeg")}).json()
    assert r[0]["url"].startswith("/media/files/")
    assert client.get(r[0]["url"]).status_code == 200
    assert len(client.get("/media").json()) == 1


def test_comments(client):
    c = client.get("/comments").json()[0]
    r = client.post(f"/comments/{c['id']}/reply", json={"text": "Danke!"}).json()
    assert r["replied"] is True
