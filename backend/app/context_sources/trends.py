"""Context source: trends. Owner: P3 (Team A).

Live: Google Trends "trending now" feed for Germany -> LangChain chain -> Claude keeps only what a café
can use for a post. Most trending searches are not about food or the city, so an empty pick is normal:
then the fixture (data/fixtures/trends.json) is served, marked degraded. Reliability over freshness.
"""

from datetime import date

from app.context_sources.langchain_common import fetch_with_fallback
from app.schemas import ContextComponentResult

FEEDS = ["https://trends.google.com/trending/rss?geo=DE"]


class TrendsSource:
    name = "trends"

    async def fetch(self, cafe_id: int, day: date) -> ContextComponentResult:
        return await fetch_with_fallback(self.name, "trends", FEEDS, cafe_id, day)
