"""Context source: calendar. Owner: P2 (Team A).

Live version: Bavarian holidays (holidays lib, subdiv="BY"), data/synthetic/events.json,
weather forecast from Open-Meteo (no key needed).

Until the live version is built, this returns data/fixtures/calendar.json marked degraded.
Keep the fixture as the fallback when the live version fails or times out.
"""

from datetime import date

from app.context_sources.base import fixture_result
from app.schemas import ContextComponentResult


class CalendarSource:
    name = "calendar"

    async def fetch(self, cafe_id: int, day: date) -> ContextComponentResult:
        return fixture_result(self.name)
