"""P1 core behaviour: context cache and the scheduled-posts job. Owner: P1."""

import asyncio
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.schemas import ContextComponentResult, ContextItem, Post

DAY = date(2026, 11, 28)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path / "media"))
    monkeypatch.setenv("META_DRY_RUN", "true")
    from app.config import get_config

    get_config.cache_clear()
    from app.main import app

    with TestClient(app) as c:
        yield c
    get_config.cache_clear()


class CountingSource:
    """Test double for a context source: counts calls and returns what it is told to."""

    name = "calendar"

    def __init__(self, status: str):
        self.status = status
        self.calls = 0

    async def fetch(self, cafe_id: int, day: date) -> ContextComponentResult:
        self.calls += 1
        return ContextComponentResult(
            source=self.name,
            status=self.status,
            items=[ContextItem(title="Testeintrag", summary="Nur im Test.", relevance_hint="Nur im Test.")],
            fetched_at=datetime.now(timezone.utc),
        )


def test_ok_context_result_is_cached_per_day(client):
    from app.routers.context import run_source

    source = CountingSource("ok")
    first = asyncio.run(run_source(source, DAY))
    second = asyncio.run(run_source(source, DAY))
    assert source.calls == 1
    assert second == first

    asyncio.run(run_source(source, DAY + timedelta(days=1)))
    assert source.calls == 2


def test_degraded_context_result_is_not_cached(client):
    from app.routers.context import run_source

    source = CountingSource("degraded")
    asyncio.run(run_source(source, DAY))
    asyncio.run(run_source(source, DAY))
    assert source.calls == 2


def test_failing_source_falls_back_to_degraded_fixture(client):
    from app.routers.context import run_source

    class Broken:
        name = "news"

        async def fetch(self, cafe_id: int, day: date) -> ContextComponentResult:
            raise RuntimeError("feed down")

    result = asyncio.run(run_source(Broken(), DAY))
    assert result.status == "degraded" and result.items


def _scheduled_post(client, when: datetime, post_id: str = "p1") -> Post:
    batch = client.get("/suggestions", params={"date": DAY.isoformat()}).json()
    return Post(
        id=post_id,
        suggestion_id=batch["suggestions"][0]["id"],
        platform="instagram",
        status="scheduled",
        scheduled_at=when,
    )


def test_schedule_post_stores_it_and_registers_a_job(client):
    from app import db, scheduler

    post = _scheduled_post(client, datetime.now(timezone.utc) + timedelta(hours=1))
    scheduler.schedule_post(post)
    assert db.get_post(post.id).status == "scheduled"
    assert scheduler.scheduler.get_job(f"{scheduler.POST_JOB_PREFIX}{post.id}") is not None
    assert [p["status"] for p in client.get("/posts").json()] == ["scheduled"]

    scheduler.cancel_scheduled_post(post.id)
    assert scheduler.scheduler.get_job(f"{scheduler.POST_JOB_PREFIX}{post.id}") is None


def test_schedule_post_refuses_past_times_and_unscheduled_posts(client):
    from app import db, scheduler

    past = _scheduled_post(client, datetime.now(timezone.utc) - timedelta(minutes=1))
    with pytest.raises(ValueError):
        scheduler.schedule_post(past)
    with pytest.raises(ValueError):
        scheduler.schedule_post(past.model_copy(update={"status": "publishing"}))
    assert db.get_post(past.id) is None


def test_scheduled_post_job_publishes_and_records_the_result(client):
    from app import db, scheduler

    post = _scheduled_post(client, datetime.now(timezone.utc) + timedelta(hours=1))
    scheduler.schedule_post(post)
    done = asyncio.run(scheduler.run_scheduled_post(post.id))
    assert done.status == "dry_run" and done.meta_post_id and done.published_at
    assert db.get_post(post.id).status == "dry_run"

    # Running it again must not publish a second time.
    again = asyncio.run(scheduler.run_scheduled_post(post.id))
    assert again.meta_post_id == done.meta_post_id


def test_scheduled_post_job_records_a_publish_failure(client, monkeypatch):
    from app import db, scheduler
    from app.integrations import meta

    async def boom(suggestion, platform):
        raise RuntimeError("Graph API down")

    monkeypatch.setattr(meta, "publish", boom)
    post = _scheduled_post(client, datetime.now(timezone.utc) + timedelta(hours=1))
    scheduler.schedule_post(post)
    asyncio.run(scheduler.run_scheduled_post(post.id))
    stored = db.get_post(post.id)
    assert stored.status == "failed" and "Graph API down" in stored.error


def test_restart_restores_future_posts_and_fails_missed_ones(client):
    from app import db, scheduler

    future = _scheduled_post(client, datetime.now(timezone.utc) + timedelta(hours=1), "future")
    missed = _scheduled_post(client, datetime.now(timezone.utc) - timedelta(hours=1), "missed")
    db.save_post(future)
    db.save_post(missed)

    scheduler.restore_scheduled_posts()
    assert scheduler.scheduler.get_job(f"{scheduler.POST_JOB_PREFIX}future") is not None
    assert scheduler.scheduler.get_job(f"{scheduler.POST_JOB_PREFIX}missed") is None
    assert db.get_post("future").status == "scheduled"
    stored = db.get_post("missed")
    assert stored.status == "failed" and stored.error == scheduler.MISSED_ERROR
