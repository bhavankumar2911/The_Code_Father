"""Background jobs: daily nudge + scheduled posts. Owner: P1 (Team B).

reschedule_nudge() is called on startup and whenever PUT /settings changes the nudge.
Scheduled posts (POST /posts with schedule_at) are added with schedule_post() (Phase 2).
"""

import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app import db
from app.config import get_config
from app.integrations import telegram_notify
from app.schemas import Settings

log = logging.getLogger("scheduler")
scheduler = AsyncIOScheduler(timezone=get_config().tz)
NUDGE_JOB_ID = "daily-nudge"


async def _run_nudge() -> None:
    try:
        await telegram_notify.send_nudge(db.get_settings())
    except Exception:
        log.exception("Nudge failed")


def reschedule_nudge(settings: Settings) -> None:
    if scheduler.get_job(NUDGE_JOB_ID):
        scheduler.remove_job(NUDGE_JOB_ID)
    n = settings.nudge
    if not n.enabled or not n.days:
        return
    scheduler.add_job(
        _run_nudge,
        CronTrigger(
            day_of_week=",".join(n.days), hour=n.time.hour, minute=n.time.minute, timezone=get_config().tz
        ),
        id=NUDGE_JOB_ID,
    )


def start() -> None:
    if not scheduler.running:
        scheduler.start()
    reschedule_nudge(db.get_settings())


def shutdown() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
