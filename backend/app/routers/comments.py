"""/comments: IG/FB comments with drafted replies. Owner: P6 (Team C).

META_DRY_RUN=true: serves data/fixtures/comments.json, and replies are only logged.
META_DRY_RUN=false: fetches the real comments of every published post through meta.py,
drafts a German reply with generator.draft_comment_reply, and sends it only on approval.
Comments are kept in the `comments` table so a reply can find its platform and keep its draft.
"""

import json
import logging

from fastapi import APIRouter, HTTPException

from app import db
from app.config import FIXTURES_DIR, get_config
from app.integrations import meta
from app.llm import generator
from app.schemas import Comment, Post, ReplyRequest

router = APIRouter(tags=["comments"])
log = logging.getLogger("comments")
_replying: set[str] = set()  # comment ids with a reply in flight, so two clicks cannot send twice


def _fixture_comments() -> list[Comment]:
    data = json.loads((FIXTURES_DIR / "comments.json").read_text(encoding="utf-8"))
    return [Comment.model_validate(c) for c in data]


def _stored_comments() -> dict[str, Comment]:
    with db.connect() as conn:
        rows = conn.execute("SELECT data FROM comments WHERE cafe_id = ?", (db.CAFE_ID,)).fetchall()
    return {c.id: c for c in (Comment.model_validate_json(r["data"]) for r in rows)}


def _save(comment: Comment) -> None:
    with db.connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO comments (id, cafe_id, data) VALUES (?, ?, ?)",
            (comment.id, db.CAFE_ID, comment.model_dump_json()),
        )


def _published_posts() -> list[Post]:
    with db.connect() as conn:
        rows = conn.execute("SELECT data FROM posts WHERE cafe_id = ?", (db.CAFE_ID,)).fetchall()
    posts = [Post.model_validate_json(r["data"]) for r in rows]
    return [p for p in posts if p.status == "published" and p.meta_post_id]


async def _draft(comment: Comment, post: Post) -> str | None:
    try:
        suggestion = db.get_suggestion(post.suggestion_id)
        caption = suggestion.caption_de if suggestion else ""
        return await generator.draft_comment_reply(comment.text, caption)
    except NotImplementedError:
        return None
    except Exception as e:
        log.warning("Could not draft a reply for %s: %s", comment.id, e)
        return None


@router.get("/comments", response_model=list[Comment])
async def list_comments() -> list[Comment]:
    if get_config().meta_dry_run:
        return _fixture_comments()
    stored = _stored_comments()
    for post in _published_posts():
        try:
            fetched = await meta.fetch_comments(post.meta_post_id, post.platform, post.id)
        except meta.MetaError as e:
            log.warning("Skipping comments of post %s: %s", post.id, e)
            continue
        for comment in fetched:
            known = stored.get(comment.id)
            if known and (known.drafted_reply or known.replied):
                continue
            drafted = await _draft(comment, post)
            stored[comment.id] = (known or comment).model_copy(update={"drafted_reply": drafted})
            _save(stored[comment.id])
    return sorted(stored.values(), key=lambda c: c.created_at, reverse=True)


@router.post("/comments/{comment_id}/reply", response_model=Comment)
async def reply(comment_id: str, req: ReplyRequest) -> Comment:
    if get_config().meta_dry_run:
        comment = next((c for c in _fixture_comments() if c.id == comment_id), None)
        if comment is None:
            raise HTTPException(404, "Kommentar nicht gefunden.")
        log.info("DRY_RUN reply to %s: %s", comment_id, req.text)
        return comment.model_copy(update={"drafted_reply": req.text, "replied": True})
    comment = _stored_comments().get(comment_id)
    if comment is None:
        raise HTTPException(404, "Kommentar nicht gefunden.")
    if comment.replied:
        raise HTTPException(409, "Auf diesen Kommentar wurde schon geantwortet.")
    if comment_id in _replying:
        raise HTTPException(409, "Die Antwort wird gerade gesendet.")
    _replying.add(comment_id)
    try:
        await meta.reply_to_comment(comment.id, comment.platform, req.text)
    except meta.MetaError as e:
        raise HTTPException(502, str(e)) from e
    finally:
        _replying.discard(comment_id)
    sent = comment.model_copy(update={"drafted_reply": req.text, "replied": True})
    _save(sent)
    return sent
