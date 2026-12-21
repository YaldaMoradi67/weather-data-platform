# AWS Weather Data Platform

![terraform](https://github.com/YaldaMoradi67/weather-data-platform/actions/workflows/terraform.yml/badge.svg)

A small serverless data platform on AWS, built entirely with **Terraform** and deployed through **GitHub Actions with OIDC** (no stored AWS keys).
Every hour it fetches current weather for cities in southern Bavaria from the free [Open-Meteo API](https://open-meteo.com/), stores it in S3 and makes it queryable with SQL in Athena.

The data is just a vehicle. The point of the project is the platform around it: modular infrastructure as code, separate environments, a secure CI/CD pipeline, tests, monitoring and documented decisions.

## Architecture

```mermaid
flowchart LR
    S[EventBridge Scheduler<br/>hourly] --> L[Lambda<br/>Python 3.13]
    L -->|HTTPS| API[(Open-Meteo API)]
    L -->|JSON Lines<br/>raw/weather/dt=YYYY-MM-DD/| B[(S3 data bucket)]
    B --> G[Glue Data Catalog<br/>partition projection]
    G --> A[Athena workgroup<br/>1 GiB scan limit]
    A --> R[(S3 results bucket)]
    L -. errors .-> CW[CloudWatch alarm] --> SNS[SNS email]

    subgraph CI/CD [GitHub Actions]
      PR[Pull request] -->|OIDC: plan role, read-only| P[fmt · validate · test · tflint · checkov · plan → PR comment]
      M[Merge to main] -->|OIDC: apply role| D[apply dev]
      W[Manual run + approval] -->|OIDC: apply role| PRD[apply prod]
    end
```

## What this project demonstrates

| Area | How |
|---|---|
| Infrastructure as Code | Terraform with reusable modules (`secure-bucket`, `storage`, `ingestion`, `analytics`), input validation, dev/prod environments |
| Remote state | S3 backend with S3-native state locking (`use_lockfile`, no DynamoDB table) |
| CI/CD | GitHub Actions: plan on every PR posted as a comment, apply on merge, protected manual prod deploy |
| Security | OIDC instead of access keys; separate read-only plan role and environment-bound apply role; least-privilege Lambda role; private, encrypted, TLS-only buckets |
| Testing | `terraform test` with a mocked AWS provider, pytest for the Lambda, tflint and checkov (skips documented in [`.checkov.yaml`](.checkov.yaml)) |
| Observability | CloudWatch alarm → SNS, X-Ray tracing, structured logs with 14-day retention |
| Cost control | Serverless only, Athena scan limit per query, S3 lifecycle rules |
| Data engineering | Date-partitioned JSON Lines, Glue partition projection (no crawler needed), SQL analysis in Athena |

## Repository layout

```
bootstrap/              One-time setup: state bucket, GitHub OIDC provider, plan + apply roles
modules/
  secure-bucket/        Private S3 bucket with a security baseline (+ tests/)
  storage/              Data and Athena results buckets
  ingestion/            Lambda, IAM, EventBridge Scheduler, alarm + SNS
  analytics/            Glue database and table, Athena workgroup, saved query
envs/
  dev/                  Dev environment (+ tests/ planning the whole stack)
  prod/                 Prod environment
src/ingest/handler.py   Lambda code (Python standard library + boto3)
tests/                  Python unit tests
docs/decisions/         Architecture decision records
.github/workflows/      CI/CD pipeline
```

## Getting started

### Prerequisites
Terraform ≥ 1.10, AWS CLI with credentials for your own AWS account, Python 3.13, a GitHub repository.
Set an [AWS Budget](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-create.html) alert first.

### 1. Bootstrap (once, locally)
```bash
cd bootstrap
cp terraform.tfvars.example terraform.tfvars   # set github_repository = "<you>/weather-data-platform"
terraform init
terraform apply
```
Bootstrap keeps its state locally (it creates the remote state bucket, so it cannot use it). `terraform.tfvars` and the state file are git-ignored.

### 2. Configure GitHub
In the repository settings:
- **Variables** (Actions → Variables): `TF_STATE_BUCKET`, `PLAN_ROLE_ARN`, `APPLY_ROLE_ARN` from the bootstrap outputs
- **Secret** (optional): `ALARM_EMAIL` for alarm notifications
- **Environments**: create `dev` and `prod`; for `prod`, add yourself as a required reviewer and allow deployments from `main` only

### 3. Deploy
Open a pull request: the pipeline runs every check and comments the plan for dev and prod. Merging to `main` deploys dev. Deploy prod by running the workflow manually and choosing `prod`.

Without GitHub, run `make plan-dev` and `make apply-dev`.

### 4. Try it
```bash
make invoke-dev            # run ingestion once instead of waiting for the hour
```
Then in the Athena console choose workgroup `weather-dev`, database `weather_dev_weather` and run the saved query **daily-summary-last-7-days**, or:
```sql
SELECT city, observed_at, temperature_c, wind_speed_kmh
FROM weather_raw
WHERE dt = date_format(current_date, '%Y-%m-%d')
ORDER BY observed_at DESC;
```

### Local checks
```bash
pip install -r requirements-dev.txt pre-commit checkov && pre-commit install
make check                 # validate, Python + Terraform tests, tflint, checkov, ruff
```

## Cost
Designed to stay within or close to the AWS free tier: 720 Lambda runs a month, a few MB in S3 and small Athena queries. The main fixed cost is the CloudWatch alarm (about 0.10 USD a month per environment). Check your own numbers with the [AWS Pricing Calculator](https://calculator.aws/).

## Teardown
```bash
make destroy-dev                                     # dev buckets are force-destroyed
terraform -chdir=envs/prod destroy                   # prod: empty the buckets first
```
The state bucket has `prevent_destroy`. Remove that line before destroying bootstrap.

## Design decisions
- [0001 – Terraform for this project](docs/decisions/0001-terraform.md)
- [0002 – GitHub OIDC with separate plan and apply roles](docs/decisions/0002-oidc-plan-apply-roles.md)
- [0003 – Partition projection instead of a Glue crawler](docs/decisions/0003-partition-projection.md)

## Lessons learned
<!-- Write this section yourself after deploying. Specific beats impressive. Prompts:
     - What broke on the first deploy, and how did you find the cause?
     - What surprised you about Terraform compared with AWS CDK?
     - Which checkov finding taught you something, and which did you decide to skip (and why)?
     - What would you change if this had to handle 1,000 cities or run every minute? -->

## Next steps
- Transform raw JSON into Parquet with a daily job and compare Athena scan costs
- Data quality checks (e.g. missing hours, implausible temperatures) with an alarm
- Permissions boundary for the apply role



## Local dashboard

A small [Streamlit](https://streamlit.io/) app in `dashboard/` queries Athena and shows the latest values, a chart over time and daily statistics per city.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r dashboard/requirements.txt

WEATHER_DASHBOARD_DEMO=1 streamlit run dashboard/app.py   # simulated data, no AWS needed
streamlit run dashboard/app.py                            # real data from Athena (uses your AWS login)
```

It uses the `weather-<env>` workgroup and `weather_<env>_weather` database, filters every query on the `dt` partition, and caches results for 10 minutes, so each refresh scans only a few KB.




## Hybrid scenario: on-prem site

[`onprem/`](onprem/README.md) adds a simulated on-prem site (Docker on your machine): a Postgres database with sensor readings and an export job that sends new rows to S3. The site authenticates with a **certificate through IAM Roles Anywhere**, with no AWS keys on-prem. One Terraform configuration manages both sides with five providers (`docker`, `postgresql`, `tls`, `random`, `aws`). The dashboard's **Hybrid** tab compares the on-prem readings with the Open-Meteo data from the cloud. See [ADR 0004](docs/decisions/0004-hybrid-roles-anywhere.md) for why Roles Anywhere instead of a VPN or access keys.