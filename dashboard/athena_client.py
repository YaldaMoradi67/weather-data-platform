"""Run a SQL query on Athena and return typed rows.

Kept free of pandas and Streamlit so it can be unit-tested with a fake client.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

_FLOAT_TYPES = {"double", "float", "real", "decimal"}
_INT_TYPES = {"integer", "int", "bigint", "smallint", "tinyint"}


def cast_value(value: str | None, athena_type: str) -> Any:
    """Athena returns every value as a string; convert it using the column type."""
    if value is None:
        return None
    kind = athena_type.lower()
    if kind in _FLOAT_TYPES:
        return float(value)
    if kind in _INT_TYPES:
        return int(value)
    if kind == "boolean":
        return value.lower() == "true"
    return value


def run_query(
    client: Any,
    sql: str,
    workgroup: str,
    database: str,
    poll_seconds: float = 1.0,
    timeout_seconds: float = 120.0,
    sleep: Callable[[float], None] = time.sleep,
) -> list[dict[str, Any]]:
    """Start a query, wait for it, and return all result rows as dicts."""
    query_id = client.start_query_execution(
        QueryString=sql,
        QueryExecutionContext={"Database": database},
        WorkGroup=workgroup,
    )["QueryExecutionId"]

    waited = 0.0
    while True:
        status = client.get_query_execution(QueryExecutionId=query_id)["QueryExecution"]["Status"]
        state = status["State"]
        if state == "SUCCEEDED":
            break
        if state in ("FAILED", "CANCELLED"):
            reason = status.get("StateChangeReason", "no reason given")
            raise RuntimeError(f"Athena query {state.lower()}: {reason}")
        if waited >= timeout_seconds:
            client.stop_query_execution(QueryExecutionId=query_id)
            raise TimeoutError(f"Athena query did not finish within {timeout_seconds:.0f} s")
        sleep(poll_seconds)
        waited += poll_seconds

    rows: list[dict[str, Any]] = []
    columns: list[str] = []
    types: list[str] = []
    first_page = True
    for page in client.get_paginator("get_query_results").paginate(QueryExecutionId=query_id):
        result_set = page["ResultSet"]
        if first_page:
            info = result_set["ResultSetMetadata"]["ColumnInfo"]
            columns = [c["Name"] for c in info]
            types = [c["Type"] for c in info]
        data = result_set["Rows"]
        if first_page:
            data = data[1:]  # for SELECT queries the first row holds the column names
            first_page = False
        for row in data:
            values = [cell.get("VarCharValue") for cell in row["Data"]]
            rows.append(
                {
                    name: cast_value(value, kind)
                    for name, value, kind in zip(columns, values, types, strict=True)
                }
            )
    return rows
