"""DailyContext + owner photos -> N suggestions. Owner: P4 (Team B).

Phase 0 state: serves data/fixtures/suggestions.json so Team C can build against it.
Phase 1: replace generate()/revise() with Claude (claude_client) + Gemini (image_gen),
working from data/fixtures/daily_context.json. Phase 2: switch to live /context.
"""

import json
import uuid
from datetime import date

from app.config import FIXTURES_DIR
from app.schemas import Suggestion, SuggestionBatch


def _fixture_batch() -> SuggestionBatch:
    data = json.loads((FIXTURES_DIR / "suggestions.json").read_text(encoding="utf-8"))
    return SuggestionBatch.model_validate(data)


async def generate(day: date, count: int, photo_ids: list[str]) -> SuggestionBatch:
    batch = _fixture_batch()
    return batch.model_copy(update={"suggestions": batch.suggestions[:count]})


async def revise(current: Suggestion, instruction: str, regenerate_image: bool) -> Suggestion:
    # Fixture behaviour: a new version that records the instruction in the rationale,
    # so the frontend can exercise the version flow. Not a real revision.
    return current.model_copy(
        update={
            "id": f"{current.id}-v{current.version + 1}-{uuid.uuid4().hex[:6]}",
            "version": current.version + 1,
            "parent_id": current.id,
            "rationale": f"{current.rationale} (Fixture: Änderungswunsch '{instruction}' noch nicht umgesetzt.)",
        }
    )


async def draft_comment_reply(comment_text: str, post_caption: str) -> str:
    """Used by Team C (P6). Phase 2: implement with claude_client + prompts.comment_reply_prompt."""
    raise NotImplementedError("draft_comment_reply is built in Phase 2 (P4).")
