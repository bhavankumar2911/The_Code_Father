"""Meta publishing and comments against a fake Graph API (no network, no token). Owner: P6."""

import httpx
import pytest

from app.config import get_config
from app.integrations import meta
from app.schemas import Suggestion

SECRET = "secret-token-value"

pytestmark = pytest.mark.anyio


@pytest.fixture()
def anyio_backend():
    return "asyncio"


@pytest.fixture()
def real_mode(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path / "media"))
    monkeypatch.setenv("META_DRY_RUN", "false")
    monkeypatch.setenv("META_GRAPH_VERSION", "v1.0")
    monkeypatch.setenv("META_PAGE_ID", "page1")
    monkeypatch.setenv("META_IG_USER_ID", "ig1")
    monkeypatch.setenv("META_PAGE_ACCESS_TOKEN", SECRET)
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://tunnel.test")
    monkeypatch.setattr(meta, "CONTAINER_POLL_SECONDS", 0)
    get_config.cache_clear()
    yield
    get_config.cache_clear()


def _suggestion() -> Suggestion:
    import json

    from app.config import FIXTURES_DIR

    data = json.loads((FIXTURES_DIR / "suggestions.json").read_text(encoding="utf-8"))
    return Suggestion.model_validate(data["suggestions"][0])


def _fake_graph(monkeypatch, routes: dict, calls: list):
    """Route (METHOD, path) -> (status, json). Records every call."""
    real_client = httpx.AsyncClient

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path.split("/", 2)[2]
        calls.append((request.method, path, dict(request.url.params), request.content.decode()))
        status, body = routes[(request.method, path)]
        return httpx.Response(status, json=body)

    monkeypatch.setattr(
        meta.httpx, "AsyncClient",
        lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw),
    )


async def test_instagram_publish_flow(real_mode, monkeypatch):
    calls: list = []
    _fake_graph(monkeypatch, {
        ("POST", "ig1/media"): (200, {"id": "c1"}),
        ("GET", "c1"): (200, {"status_code": "FINISHED"}),
        ("POST", "ig1/media_publish"): (200, {"id": "m1"}),
        ("GET", "m1"): (200, {"permalink": "https://instagram.test/p/m1"}),
    }, calls)
    s = _suggestion()
    result = await meta.publish(s, "instagram")
    assert (result.meta_post_id, result.permalink, result.dry_run) == ("m1", "https://instagram.test/p/m1", False)
    create = calls[0]
    assert f"image_url=https%3A%2F%2Ftunnel.test{s.image_url.replace('/', '%2F')}" in create[3]


async def test_facebook_publish(real_mode, monkeypatch):
    calls: list = []
    _fake_graph(monkeypatch, {
        ("POST", "page1/photos"): (200, {"id": "ph1", "post_id": "page1_9"}),
        ("GET", "page1_9"): (200, {"permalink_url": "https://facebook.test/9"}),
    }, calls)
    result = await meta.publish(_suggestion(), "facebook")
    assert result.meta_post_id == "page1_9" and result.permalink == "https://facebook.test/9"


async def test_meta_error_is_reported_without_the_token(real_mode, monkeypatch):
    _fake_graph(monkeypatch, {("POST", "page1/photos"): (400, {"error": {"message": "Invalid image"}})}, [])
    with pytest.raises(meta.MetaError) as e:
        await meta.publish(_suggestion(), "facebook")
    assert "Invalid image" in str(e.value) and SECRET not in str(e.value)


async def test_missing_config_is_named(real_mode, monkeypatch):
    monkeypatch.setenv("META_PAGE_ACCESS_TOKEN", "")
    get_config.cache_clear()
    with pytest.raises(meta.MetaError, match="META_PAGE_ACCESS_TOKEN"):
        await meta.publish(_suggestion(), "instagram")


async def test_fetch_comments_and_reply(real_mode, monkeypatch):
    calls: list = []
    _fake_graph(monkeypatch, {
        ("GET", "m1/comments"): (200, {"data": [
            {"id": "k1", "text": "Schön!", "username": "lena", "timestamp": "2026-11-28T10:00:00+0000"}]}),
        ("POST", "k1/replies"): (200, {"id": "r1"}),
    }, calls)
    comments = await meta.fetch_comments("m1", "instagram", "post-1")
    assert [(c.id, c.author, c.text) for c in comments] == [("k1", "lena", "Schön!")]
    assert await meta.reply_to_comment("k1", "instagram", "Danke!") == "r1"


async def test_unexpected_body_is_a_meta_error(real_mode, monkeypatch):
    _fake_graph(monkeypatch, {("POST", "ig1/media"): (200, ["not", "a", "dict"])}, [])
    with pytest.raises(meta.MetaError, match="keine ID"):
        await meta.publish(_suggestion(), "instagram")
