"""Generate backend/data/synthetic/sales.csv (synthetic, seeded, reproducible). Owner: P2 (Team A).

Run:  cd backend && python scripts/generate_synthetic_sales.py
Respects menu.json: seasonal items sell only in season, specials only on their weekdays.
The numbers are invented demo data, never real café sales.
"""

import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

SYN = Path(__file__).resolve().parents[1] / "data" / "synthetic"
END = date(2026, 11, 27)  # last full day before the demo date (28 Nov 2026)
DAYS = 60
WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

# Mean units per weekday (Mon-Fri). Weekends get WEEKEND_FACTOR on top.
BASE_RATE = {
    "espresso": 14,
    "cappuccino": 26,
    "filterkaffee": 11,
    "kakao": 7,
    "hafer-chai": 1.2,
    "lebkuchen-latte": 9,
    "apfelpunsch": 5,
    "apfelstrudel": 8,
    "kaesekuchen": 6,
    "zwetschgendatschi": 7,
    "stollen": 5,
    "zimtschnecke": 22,
    "croissant": 15,
    "schokotorte": 5,
    "heidelbeer-streusel": 4,
    "erdbeerkuchen": 5,
    "mandelkuchen": 3,
    "schwarzwaelder": 5,
    "espresso-con-panna": 3,
    "matcha-latte": 4,
    "iced-latte": 6,
    "eis-mokka": 4,
    "iced-matcha": 4,
    "brezel-sandwich": 7,
    "lachs-baguette": 4,
    "englisches-fruehstueck": 5,
    "waffeln": 5,
    "pancakes": 6,
}
WEEKEND_FACTOR = 1.4
CLOSED = {"mon"}  # synthetic café is closed on Mondays


def in_season(item: dict, day: date) -> bool:
    season = item.get("season")
    if not season:
        return True
    md = day.strftime("%m-%d")
    lo, hi = season["from"], season["to"]
    return lo <= md <= hi if lo <= hi else (md >= lo or md <= hi)


def available(item: dict, day: date) -> bool:
    if not in_season(item, day):
        return False
    if item.get("new_since") and day < date.fromisoformat(item["new_since"]):
        return False
    specials = item.get("special_weekdays")
    return not specials or WEEKDAYS[day.weekday()] in specials


def main() -> None:
    rng = random.Random(20261128)
    menu = json.loads((SYN / "menu.json").read_text(encoding="utf-8"))["items"]
    rows = []
    for offset in range(DAYS - 1, -1, -1):
        day = END - timedelta(days=offset)
        wd = WEEKDAYS[day.weekday()]
        if wd in CLOSED:
            continue
        factor = WEEKEND_FACTOR if wd in ("sat", "sun") else 1.0
        for item in menu:
            if not available(item, day):
                continue
            mean = BASE_RATE[item["id"]] * factor
            qty = max(0, round(rng.gauss(mean, mean * 0.25)))
            rows.append({"date": day.isoformat(), "item_id": item["id"], "quantity": qty})

    out = SYN / "sales.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["date", "item_id", "quantity"])
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows to {out}")


if __name__ == "__main__":
    main()
