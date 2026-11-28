"""GET/PUT /settings. Owner: P1 (Team B)."""

from fastapi import APIRouter

from app import db, scheduler
from app.schemas import Settings

router = APIRouter(tags=["settings"])


@router.get("/settings", response_model=Settings)
def get_settings() -> Settings:
    return db.get_settings()


@router.put("/settings", response_model=Settings)
def put_settings(settings: Settings) -> Settings:
    saved = db.save_settings(settings)
    scheduler.reschedule_nudge(saved)
    return saved
