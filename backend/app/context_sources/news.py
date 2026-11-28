"""Context source: news. Owner: P3 (Team A).

Live version: LangChain feed loader over local Nürnberg/Franken news, Claude keeps
the 3-5 items relevant for a café post. 8s budget, cached per day.

Until the live version is built, this returns data/fixtures/news.json marked degraded.
Keep the fixture as the fallback when the live version fails or times out.
"""

from datetime import date

from app.context_sources.base import fixture_result
from app.schemas import ContextComponentResult


class NewsSource:
    name = "news"

    async def fetch(self, cafe_id: int, day: date) -> ContextComponentResult:
        return fixture_result(self.name)
