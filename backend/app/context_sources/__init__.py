"""Registry of context sources. Owner: P1.

To add a source: create a module with a class that has `name` and `async fetch()`,
then add one instance to REGISTRY below.
"""

from app.context_sources.base import ContextSource
from app.context_sources.calendar import CalendarSource
from app.context_sources.menu import MenuSource
from app.context_sources.news import NewsSource
from app.context_sources.sales import SalesSource
from app.context_sources.trends import TrendsSource

REGISTRY: dict[str, ContextSource] = {
    s.name: s
    for s in [CalendarSource(), NewsSource(), SalesSource(), MenuSource(), TrendsSource()]
}
