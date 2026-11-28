"""Context source: calendar. Owner: P2 (Team A).

For the given day and the LOOKAHEAD_DAYS after it:
- Bavarian public holidays (holidays lib, subdiv="BY"),
- events from data/synthetic/events.json that are running or starting soon,
- the Open-Meteo forecast for Nürnberg-Gostenhof (free, no key): today's weather and,
  if it rains or snows on the coming weekend, a "Regen am Wochenende" item.

If the weather call fails, holidays and events are still returned but the result is
marked "degraded" (and not cached), so nobody reads it as a complete live calendar.
Full results are cached per (cafe_id, date) in the context_cache table.
"""

import json
import logging
from datetime import date, datetime, timedelta, timezone

import holidays
import httpx

from app import db
from app.config import SYNTHETIC_DIR, get_config
from app.context_sources.base import ok_result
from app.context_sources.menu import WEEKDAY_DE, WEEKDAYS
from app.schemas import ContextComponentResult, ContextItem

log = logging.getLogger("context.calendar")

LOOKAHEAD_DAYS = 7
WEATHER_TIMEOUT_S = 5  # stays inside the aggregator's 8s budget
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
LAT, LON = 49.448, 11.058  # Nürnberg-Gostenhof

# WMO weather codes used by Open-Meteo, grouped into what matters for a café post.
RAIN = set(range(51, 68)) | {80, 81, 82}
SNOW = set(range(71, 78)) | {85, 86}
STORM = {95, 96, 99}


def _describe_code(code: int) -> str:
    if code in STORM:
        return "Gewitter"
    if code in SNOW:
        return "Schnee"
    if code in RAIN:
        return "Regen"
    if code in (45, 48):
        return "Nebel"
    if code in (0, 1):
        return "sonnig"
    return "bewölkt"


def _fmt(d: date) -> str:
    return d.strftime("%d.%m.%Y")


def holiday_items(day: date) -> list[ContextItem]:
    end = day + timedelta(days=LOOKAHEAD_DAYS)
    by = holidays.Germany(subdiv="BY", years={day.year, end.year}, language="de")
    out = []
    for d, name in sorted(by.items()):
        if day <= d <= end:
            when = "heute" if d == day else f"am {WEEKDAY_DE[WEEKDAYS[d.weekday()]]}, {_fmt(d)}"
            out.append(ContextItem(
                title=f"Feiertag: {name}",
                summary=f"{name} ist {when}, gesetzlicher Feiertag in Bayern.",
                relevance_hint="Feiertage verändern, wann und wie viele Gäste kommen.",
                tags=["feiertag", "bayern"],
                date=d,
            ))
    return out


def event_items(day: date) -> list[ContextItem]:
    data = json.loads((SYNTHETIC_DIR / "events.json").read_text(encoding="utf-8"))
    end = day + timedelta(days=LOOKAHEAD_DAYS)
    out = []
    for e in data["events"]:
        start, stop = date.fromisoformat(e["start"]), date.fromisoformat(e["end"])
        if start <= end and stop >= day:
            out.append(ContextItem(
                title=e["title"] + (" läuft" if start < day <= stop and start != stop else ""),
                summary=e["summary"],
                relevance_hint=e["relevance_hint"],
                tags=e.get("tags", []),
                date=start,
            ))
    return out


async def fetch_forecast(day: date) -> dict:
    params = {
        "latitude": LAT,
        "longitude": LON,
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum",
        "timezone": get_config().tz,
        "start_date": day.isoformat(),
        "end_date": (day + timedelta(days=LOOKAHEAD_DAYS - 1)).isoformat(),
    }
    async with httpx.AsyncClient(timeout=WEATHER_TIMEOUT_S) as http:
        r = await http.get(OPEN_METEO_URL, params=params)
        r.raise_for_status()
        daily = r.json()["daily"]
    return {
        date.fromisoformat(t): {
            "code": int(daily["weather_code"][i]),
            "tmax": daily["temperature_2m_max"][i],
            "tmin": daily["temperature_2m_min"][i],
            "rain_mm": daily["precipitation_sum"][i] or 0.0,
        }
        for i, t in enumerate(daily["time"])
        if daily["weather_code"][i] is not None
    }


def weather_items(day: date, forecast: dict) -> list[ContextItem]:
    out = []
    today = forecast.get(day)
    if today:
        out.append(ContextItem(
            title=f"Wetter heute: {_describe_code(today['code'])}",
            summary=f"Open-Meteo-Vorhersage für Nürnberg: {_describe_code(today['code'])}, "
                    f"{round(today['tmin'])} bis {round(today['tmax'])} Grad.",
            relevance_hint="Kalt oder nass: warme Getränke und ein gemütlicher Platz drinnen. "
                           "Sonnig: gute Stimmung für helle, freundliche Bilder.",
            tags=["wetter", _describe_code(today["code"]).lower()],
            date=day,
        ))

    # The next weekend only: Sat+Sun, or just Sunday when `day` is a Sunday.
    first = next((d for d in sorted(forecast) if d >= day and d.weekday() >= 5), None)
    weekend = [d for d in sorted(forecast) if first and first <= d <= first + timedelta(days=6 - first.weekday())]
    wet = [d for d in weekend if forecast[d]["code"] in RAIN | SNOW | STORM or forecast[d]["rain_mm"] >= 1.0]
    if wet:
        days = " und ".join(WEEKDAY_DE[WEEKDAYS[d.weekday()]] for d in wet)
        tmin = round(min(forecast[d]["tmin"] for d in wet))
        tmax = round(max(forecast[d]["tmax"] for d in wet))
        snow = any(forecast[d]["code"] in SNOW for d in wet)
        out.append(ContextItem(
            title="Schnee am Wochenende" if snow else "Regen am Wochenende",
            summary=f"Open-Meteo-Vorhersage: {days} {'Schnee' if snow else 'Regen'}, {tmin} bis {tmax} Grad.",
            relevance_hint="Bei schlechtem Wetter funktionieren Posts über warme Getränke und einen gemütlichen Platz drinnen.",
            tags=["wetter", "schnee" if snow else "regen", "wochenende"],
            date=wet[0],
        ))
    return out


def _cached(cafe_id: int, day: date) -> ContextComponentResult | None:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT data FROM context_cache WHERE cafe_id = ? AND source = ? AND date = ?",
            (cafe_id, CalendarSource.name, day.isoformat()),
        ).fetchone()
    return ContextComponentResult.model_validate_json(row["data"]) if row else None


def _store(cafe_id: int, day: date, result: ContextComponentResult) -> None:
    with db.connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO context_cache (cafe_id, source, date, data) VALUES (?, ?, ?, ?)",
            (cafe_id, CalendarSource.name, day.isoformat(), result.model_dump_json()),
        )


class CalendarSource:
    name = "calendar"

    async def fetch(self, cafe_id: int, day: date) -> ContextComponentResult:
        cached = _cached(cafe_id, day)
        if cached:
            return cached

        items = event_items(day) + holiday_items(day)
        try:
            items += weather_items(day, await fetch_forecast(day))
        except Exception:
            log.warning("Open-Meteo forecast failed for %s, calendar is degraded", day, exc_info=True)
            if not items:
                raise  # nothing live at all: let /context use the fixture
            return ContextComponentResult(
                source=self.name, status="degraded", items=items, fetched_at=datetime.now(timezone.utc)
            )

        result = ok_result(self.name, items)
        _store(cafe_id, day, result)
        return result
