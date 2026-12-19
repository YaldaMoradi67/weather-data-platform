import random
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlparse

import exporter
import simulator

SITES = [
    {"site": "Office Muenchen", "city": "Muenchen", "latitude": 48.1, "longitude": 11.5, "offset_c": 1.0},
    {"site": "Plant Ingolstadt", "city": "Ingolstadt", "latitude": 48.7, "longitude": 11.4, "offset_c": -1.0},
]
NOW = datetime(2026, 12, 19, 15, 30, 42, tzinfo=UTC)


class NoNoise(random.Random):
    def gauss(self, mu=0.0, sigma=1.0):
        return 0.0


def test_api_url_modes():
    current = parse_qs(urlparse(simulator.api_url(SITES, "current")).query)
    hourly = parse_qs(urlparse(simulator.api_url(SITES, "hourly")).query)
    assert current["latitude"] == ["48.1,48.7"]
    assert "current" in current and "hourly" not in current
    assert hourly["past_days"] == ["2"]


def test_current_readings_apply_site_offset():
    payload = [{"current": {"temperature_2m": 2.0, "relative_humidity_2m": 80}}] * 2
    readings = simulator.current_readings(SITES, payload, NOW, NoNoise())
    assert [r["temperature_c"] for r in readings] == [3.0, 1.0]
    assert readings[0]["measured_at"] == datetime(2026, 12, 19, 15, 30, tzinfo=UTC)


def test_backfill_skips_future_hours_and_gaps():
    hourly = {
        "hourly": {
            "time": ["2026-12-19T14:00", "2026-12-19T15:00", "2026-12-19T16:00", "2026-12-19T13:00"],
            "temperature_2m": [1.0, 2.0, 3.0, None],
            "relative_humidity_2m": [80, 81, 82, 83],
        }
    }
    readings = simulator.backfill_readings(SITES[:1], [hourly], NOW, NoNoise())
    assert [r["measured_at"].hour for r in readings] == [14, 15]


def test_to_record_and_partitioning():
    exported_at = datetime(2026, 12, 19, 16, 0, tzinfo=UTC)
    rows = [
        (1, "Office Muenchen", "Muenchen", datetime(2026, 12, 18, 23, 0, tzinfo=UTC), 1.5, 80.0),
        (2, "Office Muenchen", "Muenchen", datetime(2026, 12, 19, 0, 0, tzinfo=UTC), 1.0, 82.0),
    ]
    records = [exporter.to_record(r, exported_at) for r in rows]
    assert records[0]["measured_at"] == "2026-12-18T23:00"
    assert records[0]["exported_at"] == "2026-12-19T16:00:00+00:00"
    assert sorted(exporter.partition(records)) == ["2026-12-18", "2026-12-19"]
