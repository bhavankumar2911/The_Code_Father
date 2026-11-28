"""Context source: sales. Owner: P2 (Team A).

Live version: read data/synthetic/sales.csv and derive best sellers, slow movers
and weekday patterns.

Until the live version is built, this returns data/fixtures/sales.json marked degraded.
Keep the fixture as the fallback when the live version fails or times out.
"""

from datetime import date

from app.context_sources.base import fixture_result
from app.schemas import ContextComponentResult


class SalesSource:
    name = "sales"

    async def fetch(self, cafe_id: int, day: date) -> ContextComponentResult:
        return fixture_result(self.name)
