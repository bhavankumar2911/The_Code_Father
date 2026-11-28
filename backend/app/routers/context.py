"""/context aggregator + one endpoint per context source. Owner: P1 (Team B).

/context/<name> exists for every source in REGISTRY. /context calls all of them
concurrently with a per-source timeout; a failing source falls back to its fixture
(status="degraded") and never breaks the response.

Live results (status="ok") are cached per (cafe_id, source, date) in SQLite, so a demo
does not hit external APIs twice. Degraded results are never cached: the next request
tries the live source again. scripts/reset_demo.sh clears the cache with the DB.
"""

import asyncio
import json
import logging
from datetime import date

from fastapi import APIRouter, Query

from app import db
from app.config import SYNTHETIC_DIR, today
from app.context_sources import REGISTRY
from app.context_sources.base import ContextSource, fixture_result
from app.schemas import CafeProfile, ContextComponentResult, DailyContext

router = APIRouter(tags=["context"])
log = logging.getLogger("context")
SOURCE_TIMEOUT_S = 8


def cafe_profile() -> CafeProfile:
    data = json.loads((SYNTHETIC_DIR / "cafe_profile.json").read_text(encoding="utf-8"))
    return CafeProfile.model_validate(data)


async def run_source(source: ContextSource, day: date) -> ContextComponentResult:
    try:
        cached = db.get_cached_context(source.name, day.isoformat())
        if cached is not None:
            return cached
        result = await asyncio.wait_for(source.fetch(db.CAFE_ID, day), SOURCE_TIMEOUT_S)
        if result.status == "ok":
            db.cache_context(result, day.isoformat())
        return result
    except Exception:
        log.exception("Context source %s failed, using fixture", source.name)
        return fixture_result(source.name)


async def build_context(day: date) -> DailyContext:
    results = await asyncio.gather(*(run_source(s, day) for s in REGISTRY.values()))
    return DailyContext(cafe=cafe_profile(), date=day, components={r.source: r for r in results})


def _make_endpoint(source: ContextSource):
    async def endpoint(date: date | None = Query(None)) -> ContextComponentResult:
        return await run_source(source, date or today())

    endpoint.__name__ = f"context_{source.name}"
    return endpoint


for _name, _source in REGISTRY.items():
    router.add_api_route(
        f"/context/{_name}", _make_endpoint(_source), methods=["GET"], response_model=ContextComponentResult
    )


@router.get("/context", response_model=DailyContext)
async def get_context(date: date | None = Query(None)) -> DailyContext:
    return await build_context(date or today())
