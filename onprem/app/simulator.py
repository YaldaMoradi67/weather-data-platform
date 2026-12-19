"""Simulated on-prem sensor application.

Each site has a rooftop sensor. Its reading is the public Open-Meteo value plus a
site-specific offset and some noise, so the data is plausible and the comparison
in the dashboard is meaningful. The values are simulated, not measured.

On first start it backfills the last two days from Open-Meteo's hourly data,
then records one reading per site every INTERVAL_SECONDS.
"""

from __future__ import annotations

import json
import logging
import os
import random
import time
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from typing import Any

import psycopg

logging.basicConfig(level=logging.INFO, format="%(asctime)s simulator %(levelname)s %(message)s")
LOG = logging.getLogger(__name__)

API_URL = "https://api.open-meteo.com/v1/forecast"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sensors.sensor_readings (
    reading_id    bigserial PRIMARY KEY,
    site          text             NOT NULL,
    city          text             NOT NULL,
    measured_at   timestamptz      NOT NULL,
    temperature_c double precision NOT NULL,
    humidity_pct  double precision,
    created_at    timestamptz      NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS sensor_readings_measured_at ON sensors.sensor_readings (measured_at);
"""

INSERT_SQL = """
INSERT INTO sensors.sensor_readings (site, city, measured_at, temperature_c, humidity_pct)
VALUES (%(site)s, %(city)s, %(measured_at)s, %(temperature_c)s, %(humidity_pct)s)
"""


def api_url(sites: list[dict[str, Any]], mode: str) -> str:
    params = {
        "latitude": ",".join(str(s["latitude"]) for s in sites),
        "longitude": ",".join(str(s["longitude"]) for s in sites),
        "timezone": "UTC",
    }
    if mode == "current":
        params["current"] = "temperature_2m,relative_humidity_2m"
    else:
        params.update(hourly="temperature_2m,relative_humidity_2m", past_days="2", forecast_days="1")
    return f"{API_URL}?{urllib.parse.urlencode(params)}"


def fetch(url: str, opener=urllib.request.urlopen) -> list[dict[str, Any]]:
    with opener(url, timeout=15) as response:
        payload = json.load(response)
    return payload if isinstance(payload, list) else [payload]


def sensor_value(api_value: float, offset: float, rng: random.Random) -> float:
    return round(api_value + offset + rng.gauss(0, 0.3), 2)


def current_readings(
    sites: list[dict[str, Any]], payload: list[dict[str, Any]], now: datetime, rng: random.Random
) -> list[dict[str, Any]]:
    readings = []
    for site, item in zip(sites, payload, strict=True):
        current = item["current"]
        readings.append(
            {
                "site": site["site"],
                "city": site["city"],
                "measured_at": now.replace(second=0, microsecond=0),
                "temperature_c": sensor_value(current["temperature_2m"], site["offset_c"], rng),
                "humidity_pct": current.get("relative_humidity_2m"),
            }
        )
    return readings


def backfill_readings(
    sites: list[dict[str, Any]], payload: list[dict[str, Any]], now: datetime, rng: random.Random
) -> list[dict[str, Any]]:
    """Hourly readings from the API's past data, up to (not after) now."""
    readings = []
    for site, item in zip(sites, payload, strict=True):
        hourly = item["hourly"]
        for ts, temp, hum in zip(
            hourly["time"], hourly["temperature_2m"], hourly["relative_humidity_2m"], strict=True
        ):
            measured_at = datetime.fromisoformat(ts).replace(tzinfo=UTC)
            if measured_at > now or temp is None:
                continue
            readings.append(
                {
                    "site": site["site"],
                    "city": site["city"],
                    "measured_at": measured_at,
                    "temperature_c": sensor_value(temp, site["offset_c"], rng),
                    "humidity_pct": hum,
                }
            )
    return readings


def ensure_schema(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        cur.execute(SCHEMA_SQL)
    conn.commit()


def is_empty(conn: psycopg.Connection) -> bool:
    with conn.cursor() as cur:
        cur.execute("SELECT NOT EXISTS (SELECT 1 FROM sensors.sensor_readings)")
        return cur.fetchone()[0]


def insert(conn: psycopg.Connection, readings: list[dict[str, Any]]) -> None:
    with conn.cursor() as cur:
        cur.executemany(INSERT_SQL, readings)
    conn.commit()


def main() -> None:
    sites = json.loads(os.environ["SITES"])
    interval = int(os.environ.get("INTERVAL_SECONDS", "300"))
    rng = random.Random()

    with psycopg.connect() as conn:  # connection settings come from the PG* environment variables
        ensure_schema(conn)
        if is_empty(conn):
            readings = backfill_readings(sites, fetch(api_url(sites, "hourly")), datetime.now(UTC), rng)
            insert(conn, readings)
            LOG.info("backfilled %d readings", len(readings))

        while True:
            try:
                readings = current_readings(sites, fetch(api_url(sites, "current")), datetime.now(UTC), rng)
                insert(conn, readings)
                LOG.info("recorded %d readings", len(readings))
            except Exception:  # keep the site running; the next cycle tries again
                conn.rollback()
                LOG.exception("could not record readings")
            time.sleep(interval)


if __name__ == "__main__":
    main()
