"""/suggestions. Owner: P4 (Team B).

A batch holds every version of every suggestion. GET returns only the latest version
of each (suggestions that no other suggestion points to as parent_id).
"""

import uuid
from datetime import date, datetime, timezone

from fastapi import APIRouter, HTTPException, Query

from app import db
from app.config import today
from app.llm import generator
from app.schemas import GenerateSuggestionsRequest, ReviseRequest, Suggestion, SuggestionBatch

router = APIRouter(tags=["suggestions"])


def _store_batch(batch: SuggestionBatch) -> SuggestionBatch:
    batch_id = uuid.uuid4().hex
    suggestions = [
        s.model_copy(update={"batch_id": batch_id, "id": f"{batch_id[:8]}-{i + 1}"})
        for i, s in enumerate(batch.suggestions)
    ]
    stored = SuggestionBatch(batch_id=batch_id, date=batch.date, suggestions=suggestions)
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO suggestion_batches (batch_id, cafe_id, date, created_at) VALUES (?, ?, ?, ?)",
            (batch_id, db.CAFE_ID, stored.date.isoformat(), datetime.now(timezone.utc).isoformat()),
        )
        conn.executemany(
            "INSERT INTO suggestions (id, batch_id, data) VALUES (?, ?, ?)",
            [(s.id, batch_id, s.model_dump_json()) for s in suggestions],
        )
    return stored


def _load_suggestion(suggestion_id: str) -> Suggestion:
    with db.connect() as conn:
        row = conn.execute("SELECT data FROM suggestions WHERE id = ?", (suggestion_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Vorschlag nicht gefunden.")
    return Suggestion.model_validate_json(row["data"])


def _latest_batch(day: date) -> SuggestionBatch | None:
    with db.connect() as conn:
        b = conn.execute(
            "SELECT batch_id FROM suggestion_batches WHERE cafe_id = ? AND date = ? ORDER BY created_at DESC LIMIT 1",
            (db.CAFE_ID, day.isoformat()),
        ).fetchone()
        if not b:
            return None
        rows = conn.execute("SELECT data FROM suggestions WHERE batch_id = ?", (b["batch_id"],)).fetchall()
    all_versions = [Suggestion.model_validate_json(r["data"]) for r in rows]
    parents = {s.parent_id for s in all_versions if s.parent_id}
    latest = sorted((s for s in all_versions if s.id not in parents), key=lambda s: s.id)
    return SuggestionBatch(batch_id=b["batch_id"], date=day, suggestions=latest)


@router.post("/suggestions", response_model=SuggestionBatch)
async def create_suggestions(req: GenerateSuggestionsRequest) -> SuggestionBatch:
    day = req.date or today()
    count = req.count or db.get_settings().suggestion_count
    return _store_batch(await generator.generate(day, count, req.photo_ids))


@router.get("/suggestions", response_model=SuggestionBatch)
async def get_suggestions(day: date | None = Query(None, alias="date")) -> SuggestionBatch:
    day = day or today()
    existing = _latest_batch(day)
    if existing:
        return existing
    return await create_suggestions(GenerateSuggestionsRequest(date=day))


@router.get("/suggestions/{suggestion_id}", response_model=Suggestion)
def get_suggestion(suggestion_id: str) -> Suggestion:
    return _load_suggestion(suggestion_id)


@router.post("/suggestions/{suggestion_id}/revise", response_model=Suggestion)
async def revise_suggestion(suggestion_id: str, req: ReviseRequest) -> Suggestion:
    current = _load_suggestion(suggestion_id)
    try:
        revised = await generator.revise(current, req.instruction, req.regenerate_image, req.photo_id)
    except ValueError as e:
        raise HTTPException(404, str(e)) from None
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO suggestions (id, batch_id, data) VALUES (?, ?, ?)",
            (revised.id, revised.batch_id, revised.model_dump_json()),
        )
    return revised
