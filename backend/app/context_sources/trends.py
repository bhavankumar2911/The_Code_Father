"""Context source: trends. Owner: P3 (Team A).

Live, with TAVILY_API_KEY: two Tavily web searches (café/drink/pastry trends and Instagram/gastro content
ideas, last 7 days) through LangChain. Without the key: the Google Trends "trending now" feed for Germany,
which rarely has anything for a café. Either way Claude keeps only what a café can use for a post.

When nothing usable is found, data/fixtures/trends.json is served marked degraded, and cached for the day.
Reliability over freshness.
"""

from datetime import date

from app.config import get_config
from app.context_sources.langchain_common import feed_loader, fetch_with_fallback, tavily_loaders
from app.schemas import ContextComponentResult

GOOGLE_TRENDS_FEED = "https://trends.google.com/trending/rss?geo=DE"


class TrendsSource:
    name = "trends"

    async def fetch(self, cafe_id: int, day: date) -> ContextComponentResult:
        if get_config().tavily_api_key:
            loaders = tavily_loaders()
        else:
            loaders = [feed_loader(GOOGLE_TRENDS_FEED, "trends")]
        return await fetch_with_fallback(self.name, "trends", loaders, cafe_id, day)
