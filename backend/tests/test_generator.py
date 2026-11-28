"""Generator behaviour without network: Claude is faked, OpenAI images are unset. Owner: P4."""

import asyncio
import json
from datetime import date, datetime, time, timezone

import pytest
from PIL import Image

from app.config import FIXTURES_DIR
from app.schemas import DailyContext

DAY = date(2026, 11, 28)


@pytest.fixture()
def gen(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path / "media"))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    from app import db
    from app.config import get_config
    from app.llm import claude_client, generator

    get_config.cache_clear()
    monkeypatch.setattr(claude_client, "_client", None)
    db.init_db()

    async def fixture_context(day):
        data = json.loads((FIXTURES_DIR / "daily_context.json").read_text(encoding="utf-8"))
        return DailyContext.model_validate(data)

    monkeypatch.setattr(generator, "build_context", fixture_context)
    yield generator
    get_config.cache_clear()


def _add_owner_photo(media_id: str) -> None:
    from app import db
    from app.config import get_config

    media = get_config().media_path
    media.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (1600, 1200), "brown").save(media / f"{media_id}.jpg", "JPEG")
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO media (id, cafe_id, filename, source, uploaded_at) VALUES (?, 1, ?, 'telegram', ?)",
            (media_id, f"{media_id}.jpg", datetime.now(timezone.utc).isoformat()),
        )


def _add_menu_photo(item: str, description: str) -> str:
    """A menu photo as scripts/seed_photos.py stores it: media row 'menu-<item>' + menu_photos row."""
    from app import db
    from app.config import get_config

    media_id = f"menu-{item}"
    media = get_config().media_path
    media.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (1200, 1200), "tan").save(media / f"{media_id}.jpg", "JPEG")
    with db.connect() as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS menu_photos (cafe_id INTEGER, menu_item_id TEXT, media_id TEXT, "
            "description TEXT, publishable INTEGER)"
        )
        conn.execute(
            "INSERT INTO media (id, cafe_id, filename, source, uploaded_at) VALUES (?, 1, ?, 'upload', ?)",
            (media_id, f"{media_id}.jpg", datetime.now(timezone.utc).isoformat()),
        )
        conn.execute("INSERT INTO menu_photos VALUES (1, ?, ?, ?, 1)", (item, media_id, description))
    return media_id


def _draft(gen, **overrides):
    base = {
        "idea": "Lebkuchen-Latte",
        "caption_de": "Neu bei uns: die Lebkuchen-Latte.",
        "hashtags": ["#nürnberg", "lebkuchenlatte", "#Nürnberg"] + [f"#tag{i}" for i in range(12)],
        "recommended_time": time(10, 30),
        "rationale": "Neues saisonales Getränk.",
        "context_refs": ["menu:Neu: Lebkuchen-Latte", "calendar:Erfundener Termin"],
        "image": {"photo_id": "photo1", "headline": "Lebkuchen-Latte"},
    }
    return gen._Draft.model_validate({**base, **overrides})


def test_without_claude_serves_labelled_fixture(gen):
    batch = asyncio.run(gen.generate(DAY, 2, []))
    assert len(batch.suggestions) == 2
    assert all(s.rationale.startswith("Fixture (Claude nicht erreichbar)") for s in batch.suggestions)
    assert all(s.image_url == "" for s in batch.suggestions)


def test_generate_uses_owner_and_menu_photos_and_cleans_output(gen, monkeypatch):
    _add_owner_photo("photo1")
    cake = _add_menu_photo("kaesekuchen", "Gebackener Käsekuchen, angeschnitten")
    menu_post = _draft(gen, idea="Käsekuchen", image={"photo_id": cake, "headline": "Cheesecake today"})
    seen = {}

    async def fake_complete(system, user, output, effort="medium"):
        seen["user"] = user
        return gen._Drafts(suggestions=[_draft(gen), menu_post, menu_post])

    monkeypatch.setattr(gen, "complete_json", fake_complete)
    batch = asyncio.run(gen.generate(DAY, 2, []))

    assert len(batch.suggestions) == 2
    owner, menu = batch.suggestions
    images = [b for b in seen["user"] if b["type"] == "image"]
    assert len(images) == 1  # only the owner's own photo is attached; menu photos are described in text
    prompt = seen["user"][-1]["text"]
    assert f"{cake}: Gebackener Käsekuchen, angeschnitten (menu item: kaesekuchen)" in prompt
    assert owner.source_photo_id == "photo1" and menu.source_photo_id == cake
    assert owner.image_source == "owner_photo" and menu.image_source == "owner_photo"  # no OpenAI key: plain crop
    from app.config import get_config

    with Image.open(get_config().media_path / menu.image_url.rsplit("/", 1)[1]) as img:
        assert img.size == (1080, 1350) and img.format == "JPEG"
    assert owner.context_refs == ["menu:Neu: Lebkuchen-Latte"]
    assert len(owner.hashtags) == 10 and owner.hashtags[:2] == ["#nürnberg", "#lebkuchenlatte"]


def test_menu_photo_is_edited_into_a_poster_when_openai_works(gen, monkeypatch):
    cake = _add_menu_photo("kaesekuchen", "Gebackener Käsekuchen")
    edits = []

    async def fake_edit(photo_path, headline):
        edits.append((photo_path.name, headline))
        return "poster.jpg"

    async def fake_complete(system, user, output, effort="medium"):
        return gen._Drafts(suggestions=[_draft(gen, image={"photo_id": cake, "headline": "Cheesecake today"})])

    monkeypatch.setattr(gen, "complete_json", fake_complete)
    monkeypatch.setattr(gen.image_gen, "edit_owner_photo", fake_edit)
    s = asyncio.run(gen.generate(DAY, 1, [])).suggestions[0]
    assert edits == [(f"{cake}.jpg", "Cheesecake today")]
    assert (s.image_url, s.image_source, s.source_photo_id) == ("/media/files/poster.jpg", "owner_photo_ai_edited", cake)


def test_failed_edit_falls_back_to_plain_crop_of_the_same_photo(gen, monkeypatch):
    cake = _add_menu_photo("kaesekuchen", "Gebackener Käsekuchen")

    async def broken_edit(photo_path, headline):
        raise gen.image_gen.ImageGenError("boom")

    async def fake_complete(system, user, output, effort="medium"):
        return gen._Drafts(suggestions=[_draft(gen, image={"photo_id": cake, "headline": "x"})])

    monkeypatch.setattr(gen, "complete_json", fake_complete)
    monkeypatch.setattr(gen.image_gen, "edit_owner_photo", broken_edit)
    s = asyncio.run(gen.generate(DAY, 1, [])).suggestions[0]
    assert s.image_source == "owner_photo" and s.source_photo_id == cake and s.image_url.endswith(".jpg")


def test_unknown_photo_id_gives_text_only_and_never_an_ai_picture(gen, monkeypatch):
    async def fake_complete(system, user, output, effort="medium"):
        return gen._Drafts(suggestions=[_draft(gen, image={"photo_id": "menu-made-up", "headline": "x"})])

    async def must_not_run(*a, **k):
        raise AssertionError("OpenAI must not be called without a real photo")

    monkeypatch.setattr(gen, "complete_json", fake_complete)
    monkeypatch.setattr(gen.image_gen, "edit_owner_photo", must_not_run)
    s = asyncio.run(gen.generate(DAY, 1, [])).suggestions[0]
    assert s.image_url == "" and s.source_photo_id is None


def test_no_ai_image_generation_exists_anymore(gen):
    assert not hasattr(gen.image_gen, "generate_mood_image")
    assert not hasattr(gen.image_gen, "generate_product_image")


def test_menu_photos_missing_table_is_not_fatal(gen):
    assert gen._menu_photos() == []


def test_revise_keeps_image_and_versions(gen, monkeypatch):
    async def fake_complete(system, user, output, effort="medium"):
        return gen._Drafts(suggestions=[_draft(gen)])

    monkeypatch.setattr(gen, "complete_json", fake_complete)
    original = asyncio.run(gen.generate(DAY, 1, [])).suggestions[0].model_copy(
        update={"id": "abc12345-1", "image_url": "/media/files/keep.jpg"}
    )

    async def fake_revise(system, user, output, effort="medium"):
        return _draft(gen, caption_de="Wärmer formuliert.")

    monkeypatch.setattr(gen, "complete_json", fake_revise)
    v2 = asyncio.run(gen.revise(original, "wärmer", regenerate_image=False))
    v3 = asyncio.run(gen.revise(v2, "kürzer", regenerate_image=False))

    assert v2.caption_de == "Wärmer formuliert." and v2.image_url == "/media/files/keep.jpg"
    assert (v2.version, v2.parent_id) == (2, "abc12345-1") and v2.id.startswith("abc12345-1-v2-")
    assert v3.parent_id == v2.id and v3.id.startswith("abc12345-1-v3-")


def test_revise_without_claude_says_so(gen):
    original = gen._fixture_batch(DAY, 1).suggestions[0]
    v2 = asyncio.run(gen.revise(original, "wärmer", regenerate_image=False))
    assert v2.version == 2 and "wurde nicht umgesetzt" in v2.rationale
    assert v2.caption_de == original.caption_de


def test_openai_edit_is_saved_as_post_jpeg_and_forbids_changing_the_food(gen, monkeypatch, tmp_path):
    import base64
    import io
    from types import SimpleNamespace

    from app.config import get_config

    src = tmp_path / "cake.jpg"
    Image.new("RGB", (900, 900), "tan").save(src, "JPEG")
    buf = io.BytesIO()
    Image.new("RGB", (1024, 1536), "navy").save(buf, "JPEG")
    seen = {}

    class FakeImages:
        async def edit(self, **kwargs):
            seen.update(kwargs)
            return SimpleNamespace(data=[SimpleNamespace(b64_json=base64.b64encode(buf.getvalue()).decode())])

    monkeypatch.setattr(gen.image_gen, "_openai", lambda: (SimpleNamespace(images=FakeImages()), "gpt-image-2"))
    name = asyncio.run(gen.image_gen.edit_owner_photo(src, "Cheesecake today"))

    assert seen["model"] == "gpt-image-2"
    assert "do not add, remove or change any product" in seen["prompt"] and "Cheesecake today" in seen["prompt"]
    with Image.open(get_config().media_path / name) as img:
        assert img.size == (1080, 1350) and img.format == "JPEG"


def test_comment_reply_raises_without_claude(gen):
    with pytest.raises(gen.ClaudeError):
        asyncio.run(gen.draft_comment_reply("Habt ihr heute offen?", "Neu: Lebkuchen-Latte"))
