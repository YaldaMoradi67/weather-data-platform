# 0003 – Partition projection instead of a Glue crawler

**Status:** accepted

## Context
Raw data lands under `raw/weather/dt=YYYY-MM-DD/`. Athena has to know about each new date partition. The usual options are a scheduled Glue crawler, `MSCK REPAIR TABLE`, or partition projection.

## Decision
Define the table schema in Terraform and use **partition projection**: Athena calculates the partitions from table properties (`projection.dt.*`, `storage.location.template`) at query time.

## Consequences
- No crawler to schedule, pay for or debug, and new data is queryable immediately.
- The schema lives in code and changes through pull requests, instead of being inferred by a crawler.
- Filtering on `dt` is required for cheap queries. The workgroup's 1 GiB scan limit is a safety net.
