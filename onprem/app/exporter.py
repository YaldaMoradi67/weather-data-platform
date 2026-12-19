"""Incremental export of new sensor readings from the on-prem database to S3.

A watermark (the highest exported reading_id) is stored in the database. Each run
reads newer rows, writes them as JSON Lines into date partitions, and only then
moves the watermark. If an upload fails, the watermark stays and the same rows
are exported again next time (at-least-once; queries de-duplicate on reading_id).

AWS credentials come from IAM Roles Anywhere through the credential_process in
AWS_CONFIG_FILE, so there are no access keys on the site.
"""

from __future__ import annotations

import json
import logging
import os
import time
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

import psycopg

logging.basicConfig(level=logging.INFO, format="%(asctime)s exporter %(levelname)s %(message)s")
LOG = logging.getLogger(__name__)

STATE_SQL = """
CREATE TABLE IF NOT EXISTS export.watermark (
    name            text   PRIMARY KEY,
    last_reading_id bigint NOT NULL
);
INSERT INTO export.watermark (name, last_reading_id) VALUES ('sensor_readings', 0)
ON CONFLICT (name) DO NOTHING;
"""

SELECT_SQL = """
SELECT reading_id, site, city, measured_at, temperature_c, humidity_pct
FROM sensors.sensor_readings
WHERE reading_id > %s
ORDER BY reading_id
LIMIT %s
"""


def ensure_state(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        cur.execute(STATE_SQL)
    conn.commit()


def source_ready(conn: psycopg.Connection) -> bool:
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass('sensors.sensor_readings') IS NOT NULL")
        return cur.fetchone()[0]


def to_record(row: tuple, exported_at: datetime) -> dict[str, Any]:
    reading_id, site, city, measured_at, temperature_c, humidity_pct = row
    return {
        "reading_id": reading_id,
        "site": site,
        "city": city,
        "measured_at": measured_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M"),
        "temperature_c": temperature_c,
        "humidity_pct": humidity_pct,
        "exported_at": exported_at.isoformat(timespec="seconds"),
    }


def partition(records: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Group records by the UTC date they were measured on (the dt= partition)."""
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        groups[record["measured_at"][:10]].append(record)
    return dict(groups)


def export_once(conn: psycopg.Connection, s3: Any, bucket: str, prefix: str, batch_size: int = 5000) -> int:
    """Export one batch. Returns the number of rows exported."""
    with conn.cursor() as cur:
        cur.execute("SELECT last_reading_id FROM export.watermark WHERE name = 'sensor_readings' FOR UPDATE")
        last_id = cur.fetchone()[0]
        cur.execute(SELECT_SQL, (last_id, batch_size))
        rows = cur.fetchall()
        if not rows:
            conn.commit()
            return 0

        exported_at = datetime.now(UTC)
        records = [to_record(row, exported_at) for row in rows]
        first, last = records[0]["reading_id"], records[-1]["reading_id"]
        for day, group in sorted(partition(records).items()):
            body = "\n".join(json.dumps(r, separators=(",", ":")) for r in group) + "\n"
            s3.put_object(
                Bucket=bucket,
                Key=f"{prefix.strip('/')}/dt={day}/{first:012d}-{last:012d}.jsonl",
                Body=body.encode("utf-8"),
                ContentType="application/x-ndjson",
            )

        # Only move the watermark after every upload succeeded.
        cur.execute(
            "UPDATE export.watermark SET last_reading_id = %s WHERE name = 'sensor_readings'", (last,)
        )
    conn.commit()
    return len(records)


def main() -> None:
    import boto3

    bucket = os.environ["BUCKET_NAME"]
    prefix = os.environ.get("S3_PREFIX", "raw/onprem/sensor_readings")
    interval = int(os.environ.get("INTERVAL_SECONDS", "300"))
    s3 = boto3.client("s3")

    with psycopg.connect() as conn:  # connection settings come from the PG* environment variables
        ensure_state(conn)
        while True:
            try:
                if not source_ready(conn):
                    LOG.info("waiting for sensors.sensor_readings to exist")
                else:
                    total = 0
                    while exported := export_once(conn, s3, bucket, prefix):
                        total += exported
                    LOG.info("exported %d readings", total)
            except Exception:  # keep running; the watermark guarantees nothing is lost
                conn.rollback()
                LOG.exception("export failed, will retry")
            time.sleep(interval)


if __name__ == "__main__":
    main()
