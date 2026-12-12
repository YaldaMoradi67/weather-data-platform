import io
import json
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlparse

import pytest

import handler

CITIES = [
    {"name": "Muenchen", "latitude": 48.1374, "longitude": 11.5755},
    {"name": "Augsburg", "latitude": 48.3705, "longitude": 10.8978},
]


def api_item(temp):
    return {
        "current": {
            "time": "2026-12-12T17:00",
            "temperature_2m": temp,
            "relative_humidity_2m": 80,
            "precipitation": 0.0,
            "wind_speed_10m": 12.5,
            "weather_code": 3,
        }
    }


class FakeResponse(io.BytesIO):
    """Behaves like the object urllib.request.urlopen returns (a context manager with read())."""


def fake_opener(payload):
    calls = []

    def opener(url, timeout):
        calls.append(url)
        return FakeResponse(json.dumps(payload).encode())

    opener.calls = calls
    return opener


class FakeS3:
    def __init__(self):
        self.objects = []

    def put_object(self, **kwargs):
        self.objects.append(kwargs)


def test_build_url_requests_all_cities_in_one_call():
    query = parse_qs(urlparse(handler.build_url(CITIES)).query)
    assert query["latitude"] == ["48.1374,48.3705"]
    assert query["longitude"] == ["11.5755,10.8978"]
    assert "temperature_2m" in query["current"][0]


def test_single_location_response_is_normalised_to_list():
    result = handler.fetch_current(CITIES[:1], opener=fake_opener(api_item(1.0)))
    assert isinstance(result, list) and len(result) == 1


def test_mismatched_result_count_raises():
    with pytest.raises(ValueError, match="Expected 2 results"):
        handler.fetch_current(CITIES, opener=fake_opener([api_item(1.0)]))


@pytest.mark.parametrize("raw", ["[]", "{}", '[{"name": "X"}]'])
def test_invalid_city_config_is_rejected(raw):
    with pytest.raises(ValueError):
        handler.load_cities(raw)


def test_handler_writes_partitioned_json_lines(monkeypatch):
    monkeypatch.setenv("BUCKET_NAME", "test-bucket")
    monkeypatch.setenv("RAW_PREFIX", "raw/weather")
    monkeypatch.setenv("CITIES", json.dumps(CITIES))
    s3 = FakeS3()
    now = datetime(2026, 12, 12, 17, 5, 9, tzinfo=UTC)

    result = handler.lambda_handler(
        {}, None, s3_client=s3, opener=fake_opener([api_item(2.5), api_item(1.5)]), now=now
    )

    assert result == {"key": "raw/weather/dt=2026-12-12/170509.jsonl", "records": 2}
    stored = s3.objects[0]
    assert stored["Bucket"] == "test-bucket"
    lines = [json.loads(line) for line in stored["Body"].decode().splitlines()]
    assert [r["city"] for r in lines] == ["Muenchen", "Augsburg"]
    assert lines[0]["temperature_c"] == 2.5
    assert lines[0]["ingested_at"] == "2026-12-12T17:05:09+00:00"
