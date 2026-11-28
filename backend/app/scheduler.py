"""Background jobs: daily nudge + scheduled posts. Owner: P1 (Team B).

reschedule_nudge() is called on startup and whenever PUT /settings changes the nudge.

Scheduled posts: the caller (POST /posts, P6) builds a Post with status="scheduled" and
scheduled_at set, then calls schedule_post(post). This module stores it, publishes it at
that time through meta.publish() and writes the outcome back to the posts table.
Jobs live in memory, so start() re-registers every stored "scheduled" post. A post whose
time passed while the API was down is marked "failed" with a reason; it is not posted late.
"""

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger

from app import db
from app.config import get_config
from app.integrations import meta, telegram_notify
from app.schemas import Post, Settings

log = logging.getLogger("scheduler")
scheduler = AsyncIOScheduler(timezone=get_config().tz)
NUDGE_JOB_ID = "daily-nudge"
POST_JOB_PREFIX = "post-"
MISSED_ERROR = "Geplanter Zeitpunkt verpasst (Server war nicht erreichbar). Bitte neu planen oder jetzt posten."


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


def _aware(moment: datetime) -> datetime:
    """A datetime without a timezone is read as café-local time."""
    return moment if moment.tzinfo else moment.replace(tzinfo=ZoneInfo(get_config().tz))


def _now() -> datetime:
    return datetime.now(ZoneInfo(get_config().tz))


async def run_scheduled_post(post_id: str) -> Post | None:
    """Publish one stored scheduled post and record what happened."""
    post = db.get_post(post_id)
    if post is None or post.status != "scheduled":
        return post
    suggestion = db.get_suggestion(post.suggestion_id)
    if suggestion is None:
        return db.save_post(post.model_copy(update={"status": "failed", "error": "Vorschlag nicht gefunden."}))
    db.save_post(post.model_copy(update={"status": "publishing"}))
    try:
        result = await meta.publish(suggestion, post.platform)
        update = {
            "status": "dry_run" if result.dry_run else "published",
            "meta_post_id": result.meta_post_id,
            "permalink": result.permalink,
            "published_at": _now(),
        }
    except Exception as e:
        log.exception("Scheduled post %s failed", post_id)
        update = {"status": "failed", "error": str(e) or type(e).__name__}
    return db.save_post(post.model_copy(update=update))


def _add_post_job(post: Post) -> None:
    scheduler.add_job(
        run_scheduled_post,
        DateTrigger(run_date=_aware(post.scheduled_at)),
        args=[post.id],
        id=f"{POST_JOB_PREFIX}{post.id}",
        replace_existing=True,
        misfire_grace_time=300,
    )


def schedule_post(post: Post) -> Post:
    """Store a post with status="scheduled" and publish it at post.scheduled_at."""
    if post.status != "scheduled" or post.scheduled_at is None:
        raise ValueError("schedule_post needs a post with status='scheduled' and scheduled_at set.")
    if _aware(post.scheduled_at) <= _now():
        raise ValueError("scheduled_at must be in the future.")
    if not scheduler.running:
        raise RuntimeError("The scheduler is not running, so the post would never be published.")
    db.save_post(post)
    _add_post_job(post)
    return post


def cancel_scheduled_post(post_id: str) -> None:
    job_id = f"{POST_JOB_PREFIX}{post_id}"
    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)


def restore_scheduled_posts() -> None:
    """Re-register stored scheduled posts after a restart. Overdue ones are marked failed."""
    for post in db.list_posts():
        if post.status != "scheduled" or post.scheduled_at is None:
            continue
        if _aware(post.scheduled_at) <= _now():
            db.save_post(post.model_copy(update={"status": "failed", "error": MISSED_ERROR}))
        else:
            _add_post_job(post)


def start() -> None:
    if not scheduler.running:
        scheduler.start()
    reschedule_nudge(db.get_settings())
    restore_scheduled_posts()


def shutdown() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
