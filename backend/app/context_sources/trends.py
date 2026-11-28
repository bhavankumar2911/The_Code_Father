"""Context source: trends. Owner: P3 (Team A).

Live version: LangChain web search for food/drink/social trends, summarised by
Claude. Prefer reliability over freshness.

Until the live version is built, this returns data/fixtures/trends.json marked degraded.
Keep the fixture as the fallback when the live version fails or times out.
"""

from datetime import date

from app.context_sources.base import fixture_result
from app.schemas import ContextComponentResult


class TrendsSource:
    name = "trends"

    async def fetch(self, cafe_id: int, day: date) -> ContextComponentResult:
        return fixture_result(self.name)
