"""SQL used by the dashboard."""

from __future__ import annotations

import datetime as dt

COLUMNS = [
    "city",
    "observed_at",
    "temperature_c",
    "relative_humidity_pct",
    "wind_speed_kmh",
    "precipitation_mm",
]


def series_sql(start: dt.date, end: dt.date) -> str:
    """One row per city and observation time in the date range.

    Filtering on the dt partition keeps the scan (and the cost) small.
    GROUP BY removes duplicates when the Lambda ran twice within the same
    observation interval (for example a manual run plus the hourly schedule).
    """
    if not isinstance(start, dt.date) or not isinstance(end, dt.date):
        raise TypeError("start and end must be dates")
    if start > end:
        raise ValueError("start must not be after end")
    return f"""
SELECT
  city,
  observed_at,
  avg(temperature_c)         AS temperature_c,
  avg(relative_humidity_pct) AS relative_humidity_pct,
  avg(wind_speed_kmh)        AS wind_speed_kmh,
  avg(precipitation_mm)      AS precipitation_mm
FROM weather_raw
WHERE dt BETWEEN '{start:%Y-%m-%d}' AND '{end:%Y-%m-%d}'
GROUP BY city, observed_at
ORDER BY observed_at, city
""".strip()


ONPREM_COLUMNS = [
    "reading_id",
    "site",
    "city",
    "measured_at",
    "temperature_c",
    "humidity_pct",
    "exported_at",
]


def onprem_sql(start: dt.date, end: dt.date) -> str:
    """Sensor readings exported from the on-prem site, filtered on the dt partition.

    The export is at-least-once, so the dashboard de-duplicates on reading_id.
    """
    if not isinstance(start, dt.date) or not isinstance(end, dt.date):
        raise TypeError("start and end must be dates")
    if start > end:
        raise ValueError("start must not be after end")
    return f"""
SELECT reading_id, site, city, measured_at, temperature_c, humidity_pct, exported_at
FROM onprem_sensor_readings
WHERE dt BETWEEN '{start:%Y-%m-%d}' AND '{end:%Y-%m-%d}'
""".strip()
