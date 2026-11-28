"""GET/PUT /settings and the manual reminder test. Owner: P1 (Team B)."""

from fastapi import APIRouter, HTTPException

from app import db, scheduler
from app.integrations import telegram_notify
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


@router.post("/nudge/test")
async def send_test_nudge() -> dict[str, bool]:
    """Send the saved reminder to Telegram right now, so the owner can check the connection."""
    try:
        await telegram_notify.send_nudge(db.get_settings())
    except telegram_notify.TelegramNotConfigured as e:
        raise HTTPException(status_code=409, detail=str(e)) from None
    except telegram_notify.TelegramSendError as e:
        raise HTTPException(status_code=502, detail=str(e)) from None
    return {"sent": True}
