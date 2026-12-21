# Hybrid scenario: simulated on-prem site

A small "data centre" on your machine (Docker) that sends sensor data to the cloud platform. Everything is created by **one Terraform configuration with five providers**:

| Provider | Manages |
|---|---|
| `docker` | Network, volume, Postgres server, two application containers |
| `postgresql` | Database, roles (`sensor_app`, `s3_exporter`), schemas, permissions |
| `tls` | A private CA for the site and the exporter's client certificate |
| `random` | Database passwords |
| `aws` | IAM Roles Anywhere trust anchor + profile, exporter IAM role, Glue table |

```mermaid
flowchart LR
    subgraph Site [On-prem site: Docker]
      SIM[sensor simulator] -->|INSERT| PG[(Postgres<br/>sensors.sensor_readings)]
      PG -->|SELECT new rows<br/>watermark| EXP[S3 exporter]
      CERT[client certificate<br/>signed by site CA] -.-> EXP
    end
    EXP -->|certificate| RA[IAM Roles Anywhere] -->|temporary credentials| EXP
    EXP -->|PutObject raw/onprem/| S3[(S3 data bucket)]
    S3 --> GL[Glue table<br/>onprem_sensor_readings] --> ATH[Athena] --> DB[Dashboard: Hybrid tab]
```

**The sensor values are simulated:** each site's reading is the public Open-Meteo value plus a site-specific offset and noise.

## How it works
- **No AWS keys on the site.** The exporter has a certificate from the site's own CA. IAM Roles Anywhere trusts that CA and exchanges the certificate for temporary credentials. The role only allows `s3:PutObject` under `raw/onprem/`, and only for the certificate with `CN=onprem-exporter`.
- **Least privilege in the database too.** The application owns its schema; the exporter can only read it (default privileges) and keeps its watermark in a separate schema.
- **Incremental, at-least-once export.** The exporter remembers the last exported `reading_id`. It moves that watermark only after all uploads for a batch succeeded, so a failed upload is retried, never lost. The dashboard de-duplicates on `reading_id`.
- **Reads the cloud side's outputs** (bucket and database name) with `terraform_remote_state`, instead of copying them.

## Run it
Prerequisites: Docker Desktop running, the `dev` environment deployed, AWS login on your machine (`aws sts get-caller-identity`).

```bash
cd onprem
cp terraform.tfvars.example terraform.tfvars        # set state_bucket
terraform init -backend-config="bucket=$(terraform -chdir=../bootstrap output -raw state_bucket_name)"
terraform plan
terraform apply
```

Check it:
```bash
docker ps                                    # onprem-postgres, onprem-sensor-simulator, onprem-s3-exporter
docker logs -f onprem-s3-exporter            # "exported N readings"
PGPASSWORD=$(terraform output -raw postgres_admin_password) \
  psql -h 127.0.0.1 -p 5433 -U postgres sensors -c "SELECT site, count(*) FROM sensors.sensor_readings GROUP BY site"
```
Then open the dashboard (`streamlit run dashboard/app.py` from the repository root) and switch to the **Hybrid** tab.

The pipeline only validates this configuration: GitHub's runners can't reach a machine on a private network. A real site would use a self-hosted runner or HCP Terraform Agents inside that network.

## Cost
IAM Roles Anywhere has no extra charge. About 300 small S3 uploads a day and a few Athena queries: cents per month.

## Teardown
```bash
terraform destroy        # containers, volume, CA, Roles Anywhere, role, Glue table
```
Destroy this **before** destroying the `dev` environment, because the Glue table lives in dev's database.

## Known limitations
- The state file holds the CA private key, the client key and database passwords. It is in the private, encrypted, TLS-only state bucket; a real setup would keep the CA in an HSM or AWS Private CA, and passwords in Vault or Secrets Manager. See [ADR 0004](../docs/decisions/0004-hybrid-roles-anywhere.md).
- Database passwords are passed to the containers as environment variables (visible with `docker inspect`).
- The certificate is renewed by `terraform apply` once less than 30 days are left; nothing renews it automatically.
