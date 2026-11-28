"""Context source interface + fixture fallback. Owner: P1.

Every source (calendar, news, sales, menu, trends) implements `ContextSource`.
A source must never raise out of `/context`: on any failure it returns its fixture
with status="degraded", so the owner of the source can see it is not live data.
"""

import json
from datetime import date, datetime, timezone
from typing import Protocol

from app.config import FIXTURES_DIR
from app.schemas import ContextComponentResult, ContextItem


class ContextSource(Protocol):
    name: str

    async def fetch(self, cafe_id: int, day: date) -> ContextComponentResult: ...


def fixture_result(name: str) -> ContextComponentResult:
    """Fixture data for `name`, always marked degraded."""
    path = FIXTURES_DIR / f"{name}.json"
    items = json.loads(path.read_text(encoding="utf-8"))
    return ContextComponentResult(
        source=name,
        status="degraded",
        items=[ContextItem.model_validate(i) for i in items],
        fetched_at=datetime.now(timezone.utc),
    )


def ok_result(name: str, items: list[ContextItem]) -> ContextComponentResult:
    return ContextComponentResult(
        source=name, status="ok", items=items, fetched_at=datetime.now(timezone.utc)
    )
