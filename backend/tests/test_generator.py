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


def _draft(gen, **overrides):
    base = {
        "idea": "Lebkuchen-Latte",
        "caption_de": "Neu bei uns: die Lebkuchen-Latte.",
        "hashtags": ["#nürnberg", "lebkuchenlatte", "#Nürnberg"] + [f"#tag{i}" for i in range(12)],
        "recommended_time": time(10, 30),
        "rationale": "Neues saisonales Getränk.",
        "context_refs": ["menu:Neu: Lebkuchen-Latte", "calendar:Erfundener Termin"],
        "image": {"kind": "owner_photo", "photo_id": "photo1", "headline": "Lebkuchen-Latte"},
    }
    return gen._Draft.model_validate({**base, **overrides})


def test_without_claude_serves_labelled_fixture(gen):
    batch = asyncio.run(gen.generate(DAY, 2, []))
    assert len(batch.suggestions) == 2
    assert all(s.rationale.startswith("Fixture (Claude nicht erreichbar)") for s in batch.suggestions)
    assert all(s.image_url == "" for s in batch.suggestions)


def test_generate_cleans_output_and_picks_images(gen, monkeypatch):
    _add_owner_photo("photo1")
    mood = _draft(gen, idea="Regen", image={"kind": "mood", "headline": "Drinnen warm", "mood_prompt": "rain on a window"})
    seen = {}

    async def fake_complete(system, user, output, effort="medium"):
        seen["user"] = user
        return gen._Drafts(suggestions=[_draft(gen), mood, mood])

    monkeypatch.setattr(gen, "complete_json", fake_complete)
    batch = asyncio.run(gen.generate(DAY, 2, []))

    assert len(batch.suggestions) == 2
    product, rain = batch.suggestions
    assert any(b["type"] == "image" for b in seen["user"])
    assert product.image_source == "owner_photo" and product.source_photo_id == "photo1"
    from app.config import get_config

    with Image.open(get_config().media_path / product.image_url.rsplit("/", 1)[1]) as img:
        assert img.size == (1080, 1350) and img.format == "JPEG"
    assert rain.image_url == "" and rain.source_photo_id is None
    assert product.context_refs == ["menu:Neu: Lebkuchen-Latte"]
    assert len(product.hashtags) == 10
    assert product.hashtags[:2] == ["#nürnberg", "#lebkuchenlatte"]


def test_product_post_never_gets_ai_image(gen, monkeypatch):
    async def fake_complete(system, user, output, effort="medium"):
        return gen._Drafts(suggestions=[_draft(gen, image={"kind": "owner_photo", "photo_id": "missing", "headline": "x"})])

    async def must_not_run(prompt):
        raise AssertionError("mood image generated for a product post")

    monkeypatch.setattr(gen, "complete_json", fake_complete)
    monkeypatch.setattr(gen.image_gen, "generate_mood_image", must_not_run)
    s = asyncio.run(gen.generate(DAY, 1, [])).suggestions[0]
    assert s.image_url == "" and s.image_source == "owner_photo"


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


def test_openai_mood_image_is_saved_as_post_jpeg(gen, monkeypatch):
    import base64
    import io
    from types import SimpleNamespace

    from app.config import get_config

    buf = io.BytesIO()
    Image.new("RGB", (1024, 1536), "navy").save(buf, "JPEG")
    seen = {}

    class FakeImages:
        async def generate(self, **kwargs):
            seen.update(kwargs)
            return SimpleNamespace(data=[SimpleNamespace(b64_json=base64.b64encode(buf.getvalue()).decode())])

    monkeypatch.setattr(gen.image_gen, "_openai", lambda: (SimpleNamespace(images=FakeImages()), "gpt-image-2"))
    name = asyncio.run(gen.image_gen.generate_mood_image("rain on a window"))

    assert seen["model"] == "gpt-image-2" and "No food" in seen["prompt"]
    with Image.open(get_config().media_path / name) as img:
        assert img.size == (1080, 1350) and img.format == "JPEG"


def test_comment_reply_raises_without_claude(gen):
    with pytest.raises(gen.ClaudeError):
        asyncio.run(gen.draft_comment_reply("Habt ihr heute offen?", "Neu: Lebkuchen-Latte"))
