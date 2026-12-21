"""Simulated data for demo mode (WEATHER_DASHBOARD_DEMO=1): try the dashboard without AWS."""

from __future__ import annotations

import datetime as dt
import math
import random
from typing import Any

# Rough winter baselines so the demo looks plausible; this is NOT real data.
_BASE_TEMP = {"Muenchen": 1.5, "Augsburg": 1.0, "Ingolstadt": 0.5, "Rosenheim": 0.0, "Landshut": 0.8}


def demo_rows(cities: list[str], start: dt.date, end: dt.date, seed: int = 7) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    rows = []
    hour = dt.datetime.combine(start, dt.time())
    stop = dt.datetime.combine(end, dt.time(23))
    while hour <= stop:
        daily = math.sin((hour.hour - 9) / 24 * 2 * math.pi)  # warmest mid-afternoon
        for i, city in enumerate(cities):
            rows.append(
                {
                    "city": city,
                    "observed_at": hour.strftime("%Y-%m-%dT%H:%M"),
                    "temperature_c": round(_BASE_TEMP.get(city, 1.0) + 3 * daily + rng.gauss(0, 0.25), 1),
                    "relative_humidity_pct": round(min(100, 80 - 12 * daily + rng.gauss(0, 4))),
                    "wind_speed_kmh": round(max(0.0, 9 + 2 * i + rng.gauss(0, 3)), 1),
                    "precipitation_mm": round(max(0.0, rng.gauss(-0.2, 0.3)), 1),
                }
            )
        hour += dt.timedelta(hours=1)
    return rows


DEMO_SITES = [
    ("Office Muenchen", "Muenchen", 1.2),
    ("Warehouse Augsburg", "Augsburg", -0.4),
    ("Plant Ingolstadt", "Ingolstadt", 0.6),
]


def demo_onprem_rows(weather_rows: list[dict[str, Any]], seed: int = 11) -> list[dict[str, Any]]:
    """Simulated on-prem sensor readings: Open-Meteo demo value + site offset + noise."""
    rng = random.Random(seed)
    exported_at = (dt.datetime.now(dt.UTC) - dt.timedelta(minutes=3)).isoformat(timespec="seconds")
    offsets = {city: (site, offset) for site, city, offset in DEMO_SITES}
    rows = []
    for i, w in enumerate(r for r in weather_rows if r["city"] in offsets):
        site, offset = offsets[w["city"]]
        rows.append(
            {
                "reading_id": i + 1,
                "site": site,
                "city": w["city"],
                "measured_at": w["observed_at"],
                "temperature_c": round(w["temperature_c"] + offset + rng.gauss(0, 0.3), 2),
                "humidity_pct": w["relative_humidity_pct"],
                "exported_at": exported_at,
            }
        )
    return rows
