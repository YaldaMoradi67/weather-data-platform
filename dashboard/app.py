"""Local dashboard for the weather data platform.

Run from the repository root:
    streamlit run dashboard/app.py                               # real data via Athena
    WEATHER_DASHBOARD_DEMO=1 streamlit run dashboard/app.py      # simulated data, no AWS

Uses your normal AWS login (aws configure / aws sso login). Every query filters on
the dt partition and results are cached for 10 minutes, so cost stays at cents.
"""

from __future__ import annotations

import datetime as dt
import os

import altair as alt
import pandas as pd
import streamlit as st

from athena_client import run_query
from demo import demo_onprem_rows, demo_rows
from queries import COLUMNS, ONPREM_COLUMNS, onprem_sql, series_sql

DEMO = os.environ.get("WEATHER_DASHBOARD_DEMO") == "1"
REGION = os.environ.get("AWS_REGION", "eu-central-1")

# Colour follows the city, never its rank: fixed order, so filtering never repaints a city.
# Slots 1-8 of a colour-blind-validated categorical palette (light mode).
CITY_ORDER = ["Muenchen", "Augsburg", "Ingolstadt", "Rosenheim", "Landshut"]
PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT_PRIMARY = "#191919"
# Two sources in the hybrid view: slots 1 and 2 of the same palette.
SOURCE_COLOURS = {"On-prem sensor": "#257de0", "Open-Meteo (cloud)": "#f47230"}
TEXT_SECONDARY = "#666666"
GRID = "#e8e8e8"

METRICS = {
    "Temperature": ("temperature_c", "°C"),
    "Humidity": ("relative_humidity_pct", "%"),
    "Wind speed": ("wind_speed_kmh", "km/h"),
    "Precipitation": ("precipitation_mm", "mm"),
}


@st.cache_data(ttl=600, show_spinner="Querying Athena …")
def load_data(environment: str, start: dt.date, end: dt.date) -> pd.DataFrame:
    if DEMO:
        rows = demo_rows(CITY_ORDER, start, end)
    else:
        import boto3

        client = boto3.client("athena", region_name=REGION)
        rows = run_query(
            client,
            series_sql(start, end),
            workgroup=f"weather-{environment}",
            database=f"weather_{environment}_weather",
        )
    df = pd.DataFrame(rows, columns=COLUMNS)
    df["observed_at"] = pd.to_datetime(df["observed_at"])
    return df


@st.cache_data(ttl=300, show_spinner="Querying on-prem data in Athena …")
def load_onprem(environment: str, start: dt.date, end: dt.date) -> pd.DataFrame:
    if DEMO:
        rows = demo_onprem_rows(demo_rows(CITY_ORDER, start, end))
    else:
        import boto3

        client = boto3.client("athena", region_name=REGION)
        rows = run_query(
            client,
            onprem_sql(start, end),
            workgroup=f"weather-{environment}",
            database=f"weather_{environment}_weather",
        )
    df = pd.DataFrame(rows, columns=ONPREM_COLUMNS).drop_duplicates("reading_id")
    df["measured_at"] = pd.to_datetime(df["measured_at"])
    df["exported_at"] = pd.to_datetime(df["exported_at"], utc=True)
    return df


def city_colours(cities: list[str]) -> alt.Scale:
    """Known cities keep their slot; unknown ones take the next free slots."""
    domain = CITY_ORDER + sorted(c for c in cities if c not in CITY_ORDER)
    domain = domain[: len(PALETTE)]
    return alt.Scale(domain=domain, range=PALETTE[: len(domain)])


def line_chart(df: pd.DataFrame, column: str, unit: str, scale: alt.Scale) -> alt.LayerChart:
    base = alt.Chart(df).encode(
        x=alt.X("observed_at:T", title=None, axis=alt.Axis(format="%d.%m. %H:%M", labelAngle=0)),
        y=alt.Y(f"{column}:Q", title=unit, scale=alt.Scale(zero=column == "precipitation_mm")),
        color=alt.Color("city:N", scale=scale, legend=alt.Legend(orient="top", title=None)),
    )
    hover = alt.selection_point(nearest=True, on="pointerover", fields=["observed_at"], empty=False)

    lines = base.mark_line(strokeWidth=2, interpolate="monotone")
    # Invisible, wide hit targets so the tooltip is easy to trigger.
    targets = base.mark_point(size=400, opacity=0).add_params(hover)
    rule = (
        alt.Chart(df)
        .mark_rule(color=TEXT_SECONDARY, strokeWidth=1)
        .encode(x="observed_at:T")
        .transform_filter(hover)
    )
    points = (
        base.mark_point(size=70, filled=True, stroke="white", strokeWidth=2)
        .encode(
            tooltip=[
                alt.Tooltip("city:N", title="City"),
                alt.Tooltip("observed_at:T", title="Observed (UTC)", format="%d.%m.%Y %H:%M"),
                alt.Tooltip(f"{column}:Q", title=unit, format=".1f"),
            ]
        )
        .transform_filter(hover)
    )
    return (
        alt.layer(lines, targets, rule, points)
        .properties(height=380)
        .configure_axis(gridColor=GRID, domain=False, labelColor=TEXT_SECONDARY, titleColor=TEXT_SECONDARY)
        .configure_view(strokeWidth=0)
        .configure_legend(labelColor=TEXT_PRIMARY)
    )


def comparison_chart(compare: pd.DataFrame, y_domain: list[float]) -> alt.FacetChart:
    colours = alt.Scale(domain=list(SOURCE_COLOURS), range=list(SOURCE_COLOURS.values()))
    base = alt.Chart().encode(
        x=alt.X("hour:T", title=None, axis=alt.Axis(format="%d.%m. %Hh", labelAngle=0, tickCount=4)),
        y=alt.Y("temperature_c:Q", title="°C", scale=alt.Scale(domain=y_domain)),
        color=alt.Color("source:N", scale=colours, legend=alt.Legend(orient="top", title=None)),
    )
    lines = base.mark_line(strokeWidth=2, interpolate="monotone")
    targets = base.mark_point(size=200, opacity=0).encode(
        tooltip=[
            alt.Tooltip("site:N", title="Site"),
            alt.Tooltip("source:N", title="Source"),
            alt.Tooltip("hour:T", title="Hour (UTC)", format="%d.%m.%Y %H:00"),
            alt.Tooltip("temperature_c:Q", title="°C", format=".1f"),
        ]
    )
    return (
        alt.layer(lines, targets, data=compare)
        .properties(height=240, width=330)
        .facet(column=alt.Column("site:N", title=None, header=alt.Header(labelFontSize=13)))
        .configure_axis(gridColor=GRID, domain=False, labelColor=TEXT_SECONDARY, titleColor=TEXT_SECONDARY)
        .configure_view(strokeWidth=0)
        .configure_legend(labelColor=TEXT_PRIMARY)
    )


def render_hybrid(
    environment: str, start: dt.date, end: dt.date, weather: pd.DataFrame, cities: list[str]
) -> None:
    st.caption(
        "Rooftop sensors at company sites write to a **Postgres database on-prem**. An export job sends "
        "new readings to S3 every few minutes, authenticated with a **certificate via IAM Roles Anywhere** "
        "(no AWS keys on-prem). The sensor values are **simulated**: Open-Meteo plus a site offset and noise."
    )
    try:
        onprem = load_onprem(environment, start, end)
    except Exception as exc:
        if "onprem_sensor_readings" in str(exc) or "TABLE_NOT_FOUND" in str(exc):
            st.info("The hybrid scenario is not deployed for this environment yet. See `onprem/README.md`.")
        else:
            st.error(f"Could not load on-prem data: {exc}")
        return

    onprem = onprem[onprem["city"].isin(cities)]
    if onprem.empty:
        st.warning("No on-prem readings in this range yet. The exporter sends new data every few minutes.")
        return

    last_export = onprem["exported_at"].max()
    minutes_ago = max(0, int((pd.Timestamp.now(tz="UTC") - last_export).total_seconds() // 60))
    k1, k2, k3 = st.columns(3)
    k1.metric("Sites", onprem["site"].nunique())
    k2.metric("Readings in range", f"{len(onprem):,}".replace(",", "."))
    k3.metric("Last export", f"{minutes_ago} min ago", help=f"{last_export:%d.%m.%Y %H:%M} UTC (exported_at)")

    # Same hour, same city: on-prem sensor vs. the cloud's Open-Meteo data.
    sensor = (
        onprem.assign(hour=onprem["measured_at"].dt.floor("h"))
        .groupby(["site", "city", "hour"], as_index=False)["temperature_c"]
        .mean()
    )
    cloud = (
        weather.assign(hour=weather["observed_at"].dt.floor("h"))
        .groupby(["city", "hour"], as_index=False)["temperature_c"]
        .mean()
    )
    paired = sensor.merge(cloud, on=["city", "hour"], suffixes=("_sensor", "_cloud"))
    if paired.empty:
        st.warning("No overlapping hours between on-prem and cloud data in this range yet.")
        return

    keys = paired[["site", "hour"]]
    compare = pd.concat(
        [
            keys.assign(source="On-prem sensor", temperature_c=paired["temperature_c_sensor"]),
            keys.assign(source="Open-Meteo (cloud)", temperature_c=paired["temperature_c_cloud"]),
        ]
    )
    low, high = compare["temperature_c"].min(), compare["temperature_c"].max()
    st.subheader("Temperature: on-prem sensor vs. Open-Meteo")
    st.altair_chart(comparison_chart(compare, [low - 1, high + 1]))

    st.subheader("Difference per site")
    summary = (
        paired.assign(diff=paired["temperature_c_sensor"] - paired["temperature_c_cloud"])
        .groupby(["site", "city"], as_index=False)
        .agg(
            avg_diff=("diff", "mean"),
            max_abs_diff=("diff", lambda d: d.abs().max()),
            hours=("diff", "count"),
        )
    )
    summary[["avg_diff", "max_abs_diff"]] = summary[["avg_diff", "max_abs_diff"]].round(2) + 0.0
    st.dataframe(
        summary,
        hide_index=True,
        width="stretch",
        column_config={
            "site": "Site",
            "city": "City",
            "avg_diff": st.column_config.NumberColumn("Avg. sensor − Open-Meteo (°C)", format="%+.2f"),
            "max_abs_diff": st.column_config.NumberColumn("Largest deviation (°C)", format="%.2f"),
            "hours": "Hours compared",
        },
    )

    with st.expander("All on-prem readings (table view)"):
        st.dataframe(onprem.sort_values("reading_id"), hide_index=True, width="stretch")


def main() -> None:
    st.set_page_config(page_title="Weather Data Platform", layout="wide")
    st.title("Weather in southern Bavaria")
    st.caption(
        "Sources: Open-Meteo, ingested hourly by AWS Lambda into S3, and sensor data exported "
        "from an on-prem site. Queried with Amazon Athena."
    )
    if DEMO:
        st.info("Demo mode: this page shows **simulated data**. No AWS calls are made.")

    today = dt.date.today()
    col_env, col_dates, col_metric = st.columns([1, 2, 3])
    environment = col_env.selectbox("Environment", ["dev", "prod"])
    picked = col_dates.date_input(
        "Date range", (today - dt.timedelta(days=6), today), max_value=today, format="DD.MM.YYYY"
    )
    metric = col_metric.radio("Measure", list(METRICS), horizontal=True)

    if not isinstance(picked, tuple) or len(picked) != 2:
        st.info("Pick an end date to load data.")
        st.stop()
    start, end = picked

    try:
        df = load_data(environment, start, end)
    except Exception as exc:  # show AWS/login problems in the page instead of a stack trace
        st.error(f"Could not load data: {exc}")
        st.caption(
            "Check that you are logged in (`aws sts get-caller-identity`), that the region is "
            f"{REGION} and that the {environment} environment is deployed."
        )
        st.stop()

    if df.empty:
        st.warning("No data in this range yet. Run the Lambda once or pick another range.")
        st.stop()

    present = [c for c in CITY_ORDER if c in set(df["city"])] + sorted(set(df["city"]) - set(CITY_ORDER))
    cities = st.multiselect("Cities", present, default=present)
    df = df[df["city"].isin(cities)]
    if df.empty:
        st.stop()

    tab_cloud, tab_hybrid = st.tabs(["Weather (cloud)", "Hybrid: on-prem sensors"])
    with tab_cloud:
        column, unit = METRICS[metric]

        # Headline numbers: latest observation per city.
        latest = df.loc[df.groupby("city")["observed_at"].idxmax()].set_index("city")
        tiles = st.columns(len(cities))
        for tile, city in zip(tiles, cities, strict=True):
            if city in latest.index:
                row = latest.loc[city]
                tile.metric(
                    city,
                    f"{row[column]:.1f} {unit}",
                    help=f"Latest observation in range: {row['observed_at']:%d.%m.%Y %H:%M} UTC",
                )

        st.subheader(f"{metric} over time")
        st.altair_chart(line_chart(df, column, unit, city_colours(present)), width="stretch")

        st.subheader(f"Daily {metric.lower()} per city")
        daily = (
            df.assign(day=df["observed_at"].dt.date)
            .groupby(["day", "city"])[column]
            .agg(minimum="min", average="mean", maximum="max", samples="count")
            .reset_index()
            .sort_values(["day", "city"], ascending=[False, True])
        )
        stats = ["minimum", "average", "maximum"]
        daily[stats] = daily[stats].round(1) + 0.0  # + 0.0 turns -0.0 into 0.0
        st.dataframe(
            daily,
            hide_index=True,
            width="stretch",
            column_config={
                "day": st.column_config.DateColumn("Day", format="DD.MM.YYYY"),
                "city": "City",
                "minimum": st.column_config.NumberColumn(f"Min ({unit})", format="%.1f"),
                "average": st.column_config.NumberColumn(f"Avg ({unit})", format="%.1f"),
                "maximum": st.column_config.NumberColumn(f"Max ({unit})", format="%.1f"),
                "samples": "Samples",
            },
        )

        with st.expander("All observations (table view)"):
            st.dataframe(df.sort_values(["observed_at", "city"]), hide_index=True, width="stretch")
            st.download_button(
                "Download CSV",
                df.to_csv(index=False).encode("utf-8"),
                file_name=f"weather_{environment}_{start}_{end}.csv",
                mime="text/csv",
            )
    with tab_hybrid:
        render_hybrid(environment, start, end, df, cities)


main()
