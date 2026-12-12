"""Fetch current weather for a list of cities from Open-Meteo and store it in S3.

One Lambda run makes one API call for all cities and writes one JSON Lines file:
    s3://<bucket>/<prefix>/dt=YYYY-MM-DD/HHMMSS.jsonl

The date partition (dt=...) is what Athena partition projection reads, so queries
filtered by date only scan the files they need.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

LOGGER = logging.getLogger()
LOGGER.setLevel(logging.INFO)

API_URL = "https://api.open-meteo.com/v1/forecast"
CURRENT_FIELDS = (
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
    "weather_code",
)


def load_cities(raw: str) -> list[dict[str, Any]]:
    """Parse and validate the CITIES environment variable (a JSON list)."""
    cities = json.loads(raw)
    if not isinstance(cities, list) or not cities:
        raise ValueError("CITIES must be a non-empty JSON list")
    for city in cities:
        missing = {"name", "latitude", "longitude"} - set(city)
        if missing:
            raise ValueError(f"City entry {city!r} is missing {sorted(missing)}")
    return cities


def build_url(cities: list[dict[str, Any]]) -> str:
    """Open-Meteo accepts comma-separated coordinates, so one request covers all cities."""
    params = {
        "latitude": ",".join(str(c["latitude"]) for c in cities),
        "longitude": ",".join(str(c["longitude"]) for c in cities),
        "current": ",".join(CURRENT_FIELDS),
        "timezone": "UTC",
    }
    return f"{API_URL}?{urllib.parse.urlencode(params)}"


def fetch_current(
    cities: list[dict[str, Any]],
    opener: Callable[..., Any] = urllib.request.urlopen,
    timeout: int = 10,
) -> list[dict[str, Any]]:
    """Call the API. It returns a dict for one location and a list for several."""
    with opener(build_url(cities), timeout=timeout) as response:
        payload = json.load(response)
    if isinstance(payload, dict):
        payload = [payload]
    if len(payload) != len(cities):
        raise ValueError(f"Expected {len(cities)} results from Open-Meteo, got {len(payload)}")
    return payload


def to_records(
    cities: list[dict[str, Any]], payload: list[dict[str, Any]], ingested_at: datetime
) -> list[dict[str, Any]]:
    """Flatten the API response into one record per city, with explicit units in the names."""
    records = []
    for city, item in zip(cities, payload, strict=True):
        current = item["current"]
        records.append(
            {
                "city": city["name"],
                "latitude": city["latitude"],
                "longitude": city["longitude"],
                "observed_at": current["time"],
                "ingested_at": ingested_at.isoformat(timespec="seconds"),
                "temperature_c": current["temperature_2m"],
                "relative_humidity_pct": current["relative_humidity_2m"],
                "precipitation_mm": current["precipitation"],
                "wind_speed_kmh": current["wind_speed_10m"],
                "weather_code": current["weather_code"],
            }
        )
    return records


def object_key(prefix: str, ingested_at: datetime) -> str:
    return f"{prefix.strip('/')}/dt={ingested_at:%Y-%m-%d}/{ingested_at:%H%M%S}.jsonl"


def lambda_handler(
    event: dict[str, Any],
    context: Any,
    s3_client: Any = None,
    opener: Callable[..., Any] = urllib.request.urlopen,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Lambda entry point. The extra arguments exist so the tests can inject fakes."""
    bucket = os.environ["BUCKET_NAME"]
    prefix = os.environ.get("RAW_PREFIX", "raw/weather")
    cities = load_cities(os.environ["CITIES"])
    ingested_at = now or datetime.now(UTC)

    payload = fetch_current(cities, opener=opener)
    records = to_records(cities, payload, ingested_at)
    body = "\n".join(json.dumps(r, separators=(",", ":")) for r in records) + "\n"
    key = object_key(prefix, ingested_at)

    if s3_client is None:
        import boto3  # available in the Lambda runtime; imported lazily to keep tests light

        s3_client = boto3.client("s3")
    s3_client.put_object(
        Bucket=bucket,
        Key=key,
        Body=body.encode("utf-8"),
        ContentType="application/x-ndjson",
    )

    LOGGER.info(json.dumps({"message": "stored weather records", "key": key, "records": len(records)}))
    return {"key": key, "records": len(records)}
