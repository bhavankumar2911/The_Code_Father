"""/comments: IG/FB comments with drafted replies. Owner: P6 (Team C).

Phase 0 state: serves data/fixtures/comments.json, and replies are only logged.
Phase 2: fetch real comments via meta.py, draft with generator.draft_comment_reply.
"""

import json
import logging

from fastapi import APIRouter, HTTPException

from app.config import FIXTURES_DIR
from app.schemas import Comment, ReplyRequest

router = APIRouter(tags=["comments"])
log = logging.getLogger("comments")


def _fixture_comments() -> list[Comment]:
    data = json.loads((FIXTURES_DIR / "comments.json").read_text(encoding="utf-8"))
    return [Comment.model_validate(c) for c in data]


@router.get("/comments", response_model=list[Comment])
def list_comments() -> list[Comment]:
    return _fixture_comments()


@router.post("/comments/{comment_id}/reply", response_model=Comment)
def reply(comment_id: str, req: ReplyRequest) -> Comment:
    comment = next((c for c in _fixture_comments() if c.id == comment_id), None)
    if comment is None:
        raise HTTPException(404, "Kommentar nicht gefunden.")
    log.info("DRY_RUN reply to %s: %s", comment_id, req.text)
    return comment.model_copy(update={"drafted_reply": req.text, "replied": True})
