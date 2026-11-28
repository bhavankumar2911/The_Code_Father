"""DailyContext + owner photos -> N suggestions. Owner: P4 (Team B).

Claude writes the ideas and captions from live /context (each source already falls back to its
fixture). Images come from owner photos (OpenAI poster, or a plain 4:5 crop without OpenAI) or an
OpenAI mood image. Without any usable image a suggestion stays text-only: image_url="".
If Claude fails, the fixture suggestions are returned with a rationale that says so.
"""

import asyncio
import base64
import io
import json
import logging
import uuid
from datetime import date, time
from pathlib import Path
from typing import Any, Literal

from PIL import Image, ImageOps
from pydantic import BaseModel

from app import db
from app.config import FIXTURES_DIR, get_config
from app.llm import image_gen, prompts
from app.llm.claude_client import ClaudeError, complete_json
from app.routers.context import build_context, cafe_profile
from app.schemas import DailyContext, Suggestion, SuggestionBatch

log = logging.getLogger("generator")

MAX_PHOTOS = 5
MAX_HASHTAGS = 10
CLAUDE_DOWN = "Claude nicht erreichbar"


# ---------- What Claude returns (internal, not part of the shared contract) ----------

class _ImagePlan(BaseModel):
    kind: Literal["owner_photo", "product_ai", "mood"]
    photo_id: str | None = None
    headline: str
    mood_prompt: str | None = None
    product_prompt: str | None = None


class _Draft(BaseModel):
    idea: str
    caption_de: str
    hashtags: list[str]
    recommended_time: time
    rationale: str
    context_refs: list[str]
    image: _ImagePlan


class _Drafts(BaseModel):
    suggestions: list[_Draft]


class _Reply(BaseModel):
    reply_de: str


class _Photo(BaseModel):
    id: str
    path: Path


# ---------- Inputs ----------

def _recent_photo_ids() -> list[str]:
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT id FROM media WHERE cafe_id = ? AND source != 'generated' ORDER BY uploaded_at DESC LIMIT ?",
            (db.CAFE_ID, MAX_PHOTOS),
        ).fetchall()
    return [r["id"] for r in rows]


def _load_photos(ids: list[str]) -> list[_Photo]:
    ids = list(dict.fromkeys(i for i in ids if i))[:MAX_PHOTOS]
    if not ids:
        return []
    with db.connect() as conn:
        rows = conn.execute(
            f"SELECT id, filename FROM media WHERE cafe_id = ? AND id IN ({','.join('?' * len(ids))})",
            (db.CAFE_ID, *ids),
        ).fetchall()
    media_dir = get_config().media_path
    by_id = {r["id"]: media_dir / r["filename"] for r in rows}
    return [_Photo(id=i, path=by_id[i]) for i in ids if i in by_id and by_id[i].is_file()]


def _photo_blocks(photos: list[_Photo]) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    for p in photos:
        try:
            img = ImageOps.exif_transpose(Image.open(p.path)).convert("RGB")
        except OSError:
            log.warning("Skipping unreadable photo %s", p.id)
            continue
        img.thumbnail((1024, 1024))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=85)
        blocks.append({"type": "text", "text": f"Foto id={p.id}:"})
        blocks.append(
            {
                "type": "image",
                "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode()},
            }
        )
    return blocks


def _context_json(ctx: DailyContext) -> str:
    data = {
        name: [item.model_dump(mode="json", exclude={"url"}, exclude_none=True) for item in comp.items]
        for name, comp in ctx.components.items()
    }
    return json.dumps(data, ensure_ascii=False, indent=1)


def _allowed_refs(ctx: DailyContext) -> set[str]:
    return {f"{name}:{item.title}" for name, comp in ctx.components.items() for item in comp.items}


# ---------- Cleaning Claude's output ----------

def _clean_hashtags(tags: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for t in tags:
        tag = "#" + t.strip().lstrip("#").replace(" ", "")
        if len(tag) > 1 and tag.lower() not in seen:
            seen.add(tag.lower())
            out.append(tag)
    return out[:MAX_HASHTAGS]


def _clean_refs(refs: list[str], allowed: set[str]) -> list[str]:
    kept = [r for r in refs if r in allowed]
    if dropped := [r for r in refs if r not in allowed]:
        log.warning("Dropped context_refs that are not in the context: %s", dropped)
    return kept


# ---------- Images ----------

async def _make_image(
    plan: _ImagePlan, photos: dict[str, _Photo], fallback: _Photo | None
) -> tuple[str, str, str | None]:
    """Returns (image_url, image_source, source_photo_id).

    A product post (kind="owner_photo") never falls back to an AI image: no photo means text-only.
    """
    if plan.kind == "owner_photo":
        photo = photos.get(plan.photo_id or "")
        if photo:
            # The owner's photo is used as it is (cropped to 4:5). It is never repainted by AI.
            try:
                return f"/media/files/{image_gen.crop_owner_photo(photo.path)}", "owner_photo", photo.id
            except OSError:
                log.warning("Could not crop photo %s", photo.id)
        return "", "owner_photo", None
    if plan.kind == "product_ai" and plan.product_prompt:
        try:
            name = await image_gen.generate_product_image(plan.product_prompt)
            return f"/media/files/{name}", "ai_generated", None
        except (image_gen.ImageGenNotReady, image_gen.ImageGenError) as e:
            log.info("Product image unavailable: %s", e)
        return "", "ai_generated", None
    try:
        name = await image_gen.generate_mood_image(plan.mood_prompt or plan.headline)
        return f"/media/files/{name}", "ai_generated", None
    except (image_gen.ImageGenNotReady, image_gen.ImageGenError) as e:
        log.info("Mood image unavailable: %s", e)
    photo = fallback
    if photo:
        try:
            return f"/media/files/{image_gen.crop_owner_photo(photo.path)}", "owner_photo", photo.id
        except OSError:
            log.warning("Could not crop photo %s", photo.id)
    return "", "owner_photo", None


# ---------- Fixture fallback ----------

def _fixture_batch(day: date, count: int) -> SuggestionBatch:
    data = json.loads((FIXTURES_DIR / "suggestions.json").read_text(encoding="utf-8"))
    batch = SuggestionBatch.model_validate(data)
    suggestions = [
        s.model_copy(
            update={
                "date": day,
                "image_url": "",
                "image_source": "owner_photo",
                "rationale": f"Fixture ({CLAUDE_DOWN}): {s.rationale}",
            }
        )
        for s in batch.suggestions[:count]
    ]
    return batch.model_copy(update={"date": day, "suggestions": suggestions})


# ---------- Public API ----------

async def generate(day: date, count: int, photo_ids: list[str]) -> SuggestionBatch:
    ctx = await build_context(day)
    photos = _load_photos(photo_ids or _recent_photo_ids())
    user = _photo_blocks(photos) + [
        {"type": "text", "text": prompts.suggestions_prompt(day, _context_json(ctx), count, [p.id for p in photos])}
    ]
    try:
        result = await complete_json(prompts.system_prompt(ctx.cafe), user, _Drafts)
    except ClaudeError as e:
        log.warning("Suggestion generation failed, serving labelled fixture: %s", e)
        return _fixture_batch(day, count)

    drafts = result.suggestions[:count]
    if len(drafts) < count:
        log.warning("Claude returned %d of %d suggestions", len(drafts), count)

    by_id = {p.id: p for p in photos}
    used = {d.image.photo_id for d in drafts if d.image.kind == "owner_photo"}
    spare = iter([p for p in photos if p.id not in used])
    fallbacks = [None if d.image.kind == "owner_photo" else next(spare, None) for d in drafts]
    images = await asyncio.gather(*(_make_image(d.image, by_id, fb) for d, fb in zip(drafts, fallbacks)))

    allowed = _allowed_refs(ctx)
    suggestions = [
        Suggestion(
            id=f"draft-{i + 1}",
            batch_id="draft",
            date=day,
            idea=d.idea,
            caption_de=d.caption_de,
            hashtags=_clean_hashtags(d.hashtags),
            image_url=url,
            image_source=source,
            source_photo_id=photo_id,
            recommended_time=d.recommended_time,
            rationale=d.rationale,
            context_refs=_clean_refs(d.context_refs, allowed),
        )
        for i, (d, (url, source, photo_id)) in enumerate(zip(drafts, images))
    ]
    return SuggestionBatch(batch_id="draft", date=day, suggestions=suggestions)


def _next_id(current: Suggestion) -> str:
    root = current.id.split("-v", 1)[0]
    return f"{root}-v{current.version + 1}-{uuid.uuid4().hex[:6]}"


async def revise(current: Suggestion, instruction: str, regenerate_image: bool, photo_id: str | None = None) -> Suggestion:
    version = {"id": _next_id(current), "version": current.version + 1, "parent_id": current.id}
    ctx = await build_context(current.date)
    photos = _load_photos([photo_id or "", current.source_photo_id or "", *_recent_photo_ids()])
    if photo_id:
        if not any(p.id == photo_id for p in photos):
            raise ValueError(f"Photo {photo_id} was not found.")
        regenerate_image = True
        instruction = (
            f"{instruction}\n"
            f"The owner chose the photo with id {photo_id} for this post. Use image.kind = \"owner_photo\" "
            f"with image.photo_id = \"{photo_id}\" and make the caption match what the photo shows."
        )
    current_json = current.model_dump_json(
        include={"idea", "caption_de", "hashtags", "recommended_time", "rationale", "context_refs", "image_source", "source_photo_id"}
    )
    prompt = prompts.revise_prompt(current.date, _context_json(ctx), current_json, instruction, [p.id for p in photos])
    try:
        draft = await complete_json(
            prompts.system_prompt(ctx.cafe), _photo_blocks(photos) + [{"type": "text", "text": prompt}], _Draft, effort="low"
        )
    except ClaudeError as e:
        log.warning("Revision failed, returning unchanged version: %s", e)
        note = f"Fixture ({CLAUDE_DOWN}): Änderungswunsch „{instruction}“ wurde nicht umgesetzt."
        return current.model_copy(update={**version, "rationale": f"{note} {current.rationale}"})

    image = {"image_url": current.image_url, "image_source": current.image_source, "source_photo_id": current.source_photo_id}
    if regenerate_image:
        fallback = next((p for p in photos if p.id == current.source_photo_id), photos[0] if photos else None)
        url, source, photo_id = await _make_image(draft.image, {p.id: p for p in photos}, fallback)
        image = {"image_url": url, "image_source": source, "source_photo_id": photo_id}

    return current.model_copy(
        update={
            **version,
            **image,
            "idea": draft.idea,
            "caption_de": draft.caption_de,
            "hashtags": _clean_hashtags(draft.hashtags),
            "recommended_time": draft.recommended_time,
            "rationale": draft.rationale,
            "context_refs": _clean_refs(draft.context_refs, _allowed_refs(ctx)),
        }
    )


async def draft_comment_reply(comment_text: str, post_caption: str) -> str:
    """English reply draft for an IG/FB comment. Used by Team C (P6).

    Raises ClaudeError when Claude is unavailable: leave Comment.drafted_reply as None then.
    """
    result = await complete_json(
        prompts.system_prompt(cafe_profile()),
        prompts.comment_reply_prompt(comment_text, post_caption),
        _Reply,
        effort="low",
    )
    return result.reply_de.strip()
