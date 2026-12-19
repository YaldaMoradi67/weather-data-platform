import datetime as dt

import pytest

from athena_client import cast_value, run_query
from queries import series_sql


def header_row(*names):
    return {"Data": [{"VarCharValue": n} for n in names]}


def data_row(*values):
    return {"Data": [{} if v is None else {"VarCharValue": v} for v in values]}


COLUMN_INFO = [
    {"Name": "city", "Type": "varchar"},
    {"Name": "temperature_c", "Type": "double"},
    {"Name": "samples", "Type": "bigint"},
]


class FakePaginator:
    def __init__(self, pages):
        self.pages = pages

    def paginate(self, **_):
        return iter(self.pages)


class FakeAthena:
    def __init__(self, states, pages):
        self.states = list(states)
        self.pages = pages
        self.started = None
        self.stopped = False

    def start_query_execution(self, **kwargs):
        self.started = kwargs
        return {"QueryExecutionId": "q-1"}

    def get_query_execution(self, **_):
        state = self.states.pop(0) if len(self.states) > 1 else self.states[0]
        return {"QueryExecution": {"Status": {"State": state, "StateChangeReason": "boom"}}}

    def stop_query_execution(self, **_):
        self.stopped = True

    def get_paginator(self, name):
        assert name == "get_query_results"
        return FakePaginator(self.pages)


def page(rows):
    return {"ResultSet": {"ResultSetMetadata": {"ColumnInfo": COLUMN_INFO}, "Rows": rows}}


def test_cast_value_uses_column_types():
    assert cast_value("1.5", "double") == 1.5
    assert cast_value("3", "bigint") == 3
    assert cast_value("true", "boolean") is True
    assert cast_value("Augsburg", "varchar") == "Augsburg"
    assert cast_value(None, "double") is None


def test_run_query_skips_header_and_reads_all_pages():
    pages = [
        page([header_row("city", "temperature_c", "samples"), data_row("Muenchen", "2.5", "24")]),
        page([data_row("Augsburg", None, "0")]),
    ]
    client = FakeAthena(["QUEUED", "RUNNING", "SUCCEEDED"], pages)

    rows = run_query(client, "SELECT 1", "weather-dev", "weather_dev_weather", sleep=lambda _: None)

    assert rows == [
        {"city": "Muenchen", "temperature_c": 2.5, "samples": 24},
        {"city": "Augsburg", "temperature_c": None, "samples": 0},
    ]
    assert client.started["WorkGroup"] == "weather-dev"
    assert client.started["QueryExecutionContext"] == {"Database": "weather_dev_weather"}


def test_run_query_raises_on_failure():
    client = FakeAthena(["FAILED"], [])
    with pytest.raises(RuntimeError, match="failed: boom"):
        run_query(client, "SELECT 1", "wg", "db", sleep=lambda _: None)


def test_run_query_stops_query_on_timeout():
    client = FakeAthena(["RUNNING"], [])
    with pytest.raises(TimeoutError):
        run_query(client, "SELECT 1", "wg", "db", poll_seconds=1, timeout_seconds=2, sleep=lambda _: None)
    assert client.stopped


def test_series_sql_filters_on_partition():
    sql = series_sql(dt.date(2026, 12, 1), dt.date(2026, 12, 7))
    assert "dt BETWEEN '2026-12-01' AND '2026-12-07'" in sql


@pytest.mark.parametrize(
    "start,end,error",
    [
        ("2026-12-01", dt.date(2026, 12, 7), TypeError),
        (dt.date(2026, 12, 8), dt.date(2026, 12, 7), ValueError),
    ],
)
def test_series_sql_rejects_bad_input(start, end, error):
    with pytest.raises(error):
        series_sql(start, end)
