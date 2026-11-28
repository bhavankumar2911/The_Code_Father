"""Context source: menu. Owner: P2 (Team A).

Live version: read data/synthetic/menu.json and surface new, seasonal and
special items for the day.

Until the live version is built, this returns data/fixtures/menu.json marked degraded.
Keep the fixture as the fallback when the live version fails or times out.
"""

from datetime import date

from app.context_sources.base import fixture_result
from app.schemas import ContextComponentResult


class MenuSource:
    name = "menu"

    async def fetch(self, cafe_id: int, day: date) -> ContextComponentResult:
        return fixture_result(self.name)
