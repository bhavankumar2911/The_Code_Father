"""Context source: menu. Owner: P2 (Team A).

Reads data/synthetic/menu.json and surfaces for the given day:
- items new on the menu (new_since within the last NEW_WINDOW_DAYS days),
- today's specials (special_weekdays),
- seasonal items that are in season today.

While menu.json is synthetic, every summary says so, so nobody mistakes it for the real menu.
Errors propagate to the /context aggregator, which falls back to data/fixtures/menu.json (degraded).
"""

import json
from datetime import date, timedelta
from functools import lru_cache

from app.config import SYNTHETIC_DIR
from app.context_sources.base import ok_result
from app.schemas import ContextComponentResult, ContextItem

NEW_WINDOW_DAYS = 14
MAX_SEASONAL = 3
WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
WEEKDAY_DE = {"mon": "Montag", "tue": "Dienstag", "wed": "Mittwoch", "thu": "Donnerstag",
              "fri": "Freitag", "sat": "Samstag", "sun": "Sonntag"}


@lru_cache
def load_menu() -> dict:
    return json.loads((SYNTHETIC_DIR / "menu.json").read_text(encoding="utf-8"))


def menu_names() -> dict[str, str]:
    return {i["id"]: i["name"] for i in load_menu()["items"]}


def source_label(kind: str) -> str:
    """Prefix for summaries, e.g. 'Synthetische Karte: '. Empty once real data is in."""
    return f"Synthetische {kind}: " if load_menu().get("synthetic") else ""


def in_season(item: dict, day: date) -> bool:
    season = item.get("season")
    if not season:
        return True
    md = day.strftime("%m-%d")
    lo, hi = season["from"], season["to"]
    return lo <= md <= hi if lo <= hi else (md >= lo or md <= hi)


def price_de(value: float) -> str:
    return f"{value:.2f}".replace(".", ",") + " €"


def _describe(item: dict) -> str:
    return f"{source_label('Karte')}{item['description']} {price_de(item['price_eur'])}."


def menu_items(day: date) -> list[ContextItem]:
    items = [i for i in load_menu()["items"] if in_season(i, day)]
    weekday = WEEKDAYS[day.weekday()]
    out: list[ContextItem] = []
    seen: set[str] = set()

    for i in items:
        since = i.get("new_since")
        if since and day - timedelta(days=NEW_WINDOW_DAYS) <= date.fromisoformat(since) <= day:
            out.append(ContextItem(
                title=f"Neu auf der Karte: {i['name']}",
                summary=_describe(i),
                relevance_hint=f"Seit {date.fromisoformat(since).strftime('%d.%m.')} neu. Neues zeigen weckt Neugier.",
                tags=["neu", i["category"]] + (["saisonal"] if i.get("season") else []),
                date=date.fromisoformat(since),
            ))
            seen.add(i["id"])

    for i in items:
        if weekday in i.get("special_weekdays", []) and i["id"] not in seen:
            out.append(ContextItem(
                title=f"Tagesspezial: {i['name']}",
                summary=_describe(i),
                relevance_hint=f"Gibt es nur am {WEEKDAY_DE[weekday]}. Ein Post heute früh bringt Gäste genau heute.",
                tags=["spezial", i["category"], WEEKDAY_DE[weekday].lower()],
                date=day,
            ))
            seen.add(i["id"])

    seasonal = [i for i in items if i.get("season") and i["id"] not in seen]
    for i in seasonal[:MAX_SEASONAL]:
        out.append(ContextItem(
            title=f"Saisonal: {i['name']}",
            summary=_describe(i),
            relevance_hint="Gibt es nur in dieser Jahreszeit. Saisonales passt zu Stimmung und Wetter.",
            tags=["saisonal", i["category"]],
        ))
    return out


class MenuSource:
    name = "menu"

    async def fetch(self, cafe_id: int, day: date) -> ContextComponentResult:
        return ok_result(self.name, menu_items(day))
