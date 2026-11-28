"""Context source: news. Owner: P3 (Team A).

Live: infranken.de Nürnberg feed -> LangChain chain -> Claude keeps the 3-5 items that matter for a
café post (see langchain_common.py). Cached per day. Any failure serves data/fixtures/news.json
marked degraded.
"""

from datetime import date

from app.context_sources.langchain_common import feed_loader, fetch_with_fallback
from app.schemas import ContextComponentResult

FEED = "https://www.infranken.de/storage/rss/rss/2.0/nuernberg.xml"


class NewsSource:
    name = "news"

    async def fetch(self, cafe_id: int, day: date) -> ContextComponentResult:
        return await fetch_with_fallback(self.name, "news", [feed_loader(FEED, "news")], cafe_id, day)
