"""Context source: sales. Owner: P2 (Team A).

Reads data/synthetic/sales.csv (date,item_id,quantity) and derives, for the 7 days
before the given day:
- the best seller per category,
- a slow mover worth promoting,
- a riser (clearly more sold than the 7 days before),
- how busy the given weekday usually is.

While the data is synthetic, every summary says so. If there is no sales data for the
window (e.g. a date after the synthetic range), fetch() raises and the /context aggregator
falls back to data/fixtures/sales.json (degraded), so nothing is presented as live.
"""

import csv
from collections import defaultdict
from datetime import date, timedelta
from functools import lru_cache

from app.config import SYNTHETIC_DIR
from app.context_sources.base import ok_result
from app.context_sources.menu import WEEKDAY_DE, WEEKDAYS, load_menu, menu_names, source_label
from app.schemas import ContextComponentResult, ContextItem

WINDOW_DAYS = 7
RISE_MIN_RATIO = 1.3
RISE_MIN_UNITS = 10
CATEGORY_PLURAL = {"kuchen": "Kuchen", "getränke": "Getränken"}


class NoSalesData(LookupError):
    pass


@lru_cache
def load_sales() -> list[tuple[date, str, int]]:
    with (SYNTHETIC_DIR / "sales.csv").open(encoding="utf-8") as f:
        return [(date.fromisoformat(r["date"]), r["item_id"], int(r["quantity"])) for r in csv.DictReader(f)]


def _totals(rows, start: date, end: date) -> dict[str, int]:
    out: dict[str, int] = defaultdict(int)
    for d, item, qty in rows:
        if start <= d < end:
            out[item] += qty
    return out


def sales_items(day: date) -> list[ContextItem]:
    rows = load_sales()
    names = menu_names()
    category = {i["id"]: i["category"] for i in load_menu()["items"]}
    specials = {i["id"] for i in load_menu()["items"] if i.get("special_weekdays")}
    label = source_label("Verkaufsdaten")

    start = day - timedelta(days=WINDOW_DAYS)
    week = _totals(rows, start, day)
    if not week:
        raise NoSalesData(f"No sales rows between {start} and {day}")
    prev = _totals(rows, start - timedelta(days=WINDOW_DAYS), start)
    out: list[ContextItem] = []

    for cat in ("kuchen", "getränke"):
        ranked = sorted((q, i) for i, q in week.items() if category.get(i) == cat)
        if ranked:
            qty, item = ranked[-1]
            out.append(ContextItem(
                title=f"Bestseller diese Woche: {names.get(item, item)}",
                summary=f"{label}{names.get(item, item)} {qty} Mal in {WINDOW_DAYS} Tagen verkauft, "
                        f"Platz 1 bei den {CATEGORY_PLURAL[cat]}.",
                relevance_hint="Beliebtes Produkt zeigen, das Gäste schon mögen.",
                tags=["bestseller", cat],
            ))

    # Items launched within the last two weeks have partial totals: never slow movers or risers.
    prev_start = start - timedelta(days=WINDOW_DAYS)
    launched = {
        i["id"] for i in load_menu()["items"]
        if i.get("new_since") and date.fromisoformat(i["new_since"]) > prev_start
    }
    # Specials only sell on one weekday, so their weekly total is not comparable either.
    regular = {i: q for i, q in week.items() if i not in specials and i not in launched}
    if regular:
        item, qty = min(regular.items(), key=lambda kv: kv[1])
        out.append(ContextItem(
            title=f"Langsam verkaufend: {names.get(item, item)}",
            summary=f"{label}{names.get(item, item)} nur {qty} Mal in {WINDOW_DAYS} Tagen verkauft.",
            relevance_hint="Kandidat für einen Post, der das Produkt bekannter macht.",
            tags=["slow-mover"] + ([category[item]] if item in category else []),
        ))

    risers = [
        (q / prev[i], i, q) for i, q in week.items()
        if i not in launched
        and prev.get(i, 0) >= RISE_MIN_UNITS and q >= RISE_MIN_UNITS and q / prev[i] >= RISE_MIN_RATIO
    ]
    if risers:
        ratio, item, qty = max(risers)
        out.append(ContextItem(
            title=f"Im Kommen: {names.get(item, item)}",
            summary=f"{label}{names.get(item, item)} {qty} Mal verkauft, "
                    f"{round((ratio - 1) * 100)} % mehr als in der Woche davor.",
            relevance_hint="Das Produkt läuft gerade an. Ein Post kann den Schwung verstärken.",
            tags=["trend"] + ([category[item]] if item in category else []),
        ))

    per_day: dict[date, int] = defaultdict(int)
    for d, _, qty in rows:
        if d < day:
            per_day[d] += qty
    wd = WEEKDAYS[day.weekday()]
    same = [q for d, q in per_day.items() if WEEKDAYS[d.weekday()] == wd]
    if same and per_day:
        avg_all = sum(per_day.values()) / len(per_day)
        diff = round((sum(same) / len(same) / avg_all - 1) * 100)
        busier = diff >= 0
        out.append(ContextItem(
            title=f"{WEEKDAY_DE[wd]}: {'mehr' if busier else 'weniger'} los als im Schnitt",
            summary=f"{label}An einem {WEEKDAY_DE[wd]} verkaufen wir im Schnitt "
                    f"{abs(diff)} % {'mehr' if busier else 'weniger'} als im Schnitt aller Öffnungstage.",
            relevance_hint="Volle Tage: früh posten, damit Gäste kommen. Ruhige Tage: ein Anreiz-Post kann helfen.",
            tags=["wochentag", WEEKDAY_DE[wd].lower()],
            date=day,
        ))
    return out


class SalesSource:
    name = "sales"

    async def fetch(self, cafe_id: int, day: date) -> ContextComponentResult:
        return ok_result(self.name, sales_items(day))
