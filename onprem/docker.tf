# The simulated on-prem site: one network, a Postgres server with a persistent
# volume, and two application containers built from ./app.

locals {
  app_files = fileset("${path.module}/app", "**")
  app_hash  = sha1(join("", [for f in local.app_files : filesha1("${path.module}/app/${f}")]))

  db_env = [
    "PGHOST=onprem-postgres",
    "PGPORT=5432",
    "PGDATABASE=${postgresql_database.sensors.name}",
  ]

  aws_config = <<-EOT
    [default]
    region = ${var.aws_region}
    credential_process = /usr/local/bin/aws_signing_helper credential-process --certificate /run/certs/exporter.pem --private-key /run/certs/exporter.key --trust-anchor-arn ${aws_rolesanywhere_trust_anchor.site.arn} --profile-arn ${aws_rolesanywhere_profile.exporter.arn} --role-arn ${aws_iam_role.exporter.arn}
  EOT
}

resource "docker_network" "site" {
  name = "onprem-site"
}

resource "docker_volume" "pgdata" {
  name = "onprem-pgdata"
}

resource "docker_image" "postgres" {
  name         = "postgres:17-alpine"
  keep_locally = true
}

resource "docker_container" "postgres" {
  name    = "onprem-postgres"
  image   = docker_image.postgres.image_id
  restart = "unless-stopped"
  env     = ["POSTGRES_PASSWORD=${random_password.postgres_admin.result}"]

  networks_advanced {
    name = docker_network.site.name
  }

  # Published on localhost only, so the Terraform PostgreSQL provider can reach it.
  ports {
    internal = 5432
    external = var.postgres_port
    ip       = "127.0.0.1"
  }

  volumes {
    volume_name    = docker_volume.pgdata.name
    container_path = "/var/lib/postgresql/data"
  }

  healthcheck {
    test     = ["CMD-SHELL", "pg_isready -U postgres"]
    interval = "5s"
    timeout  = "3s"
    retries  = 20
  }

  # Wait until the health check passes before Terraform continues.
  wait         = true
  wait_timeout = 120
}

resource "docker_image" "app" {
  name         = "weather-onprem-app:local"
  keep_locally = true

  build {
    context = "${path.module}/app"
  }

  # Rebuild when any file in ./app changes.
  triggers = {
    app_hash = local.app_hash
  }
}

resource "docker_container" "simulator" {
  name    = "onprem-sensor-simulator"
  image   = docker_image.app.image_id
  restart = "unless-stopped"
  command = ["python", "-u", "simulator.py"]

  env = concat(local.db_env, [
    "PGUSER=${postgresql_role.simulator.name}",
    "PGPASSWORD=${random_password.simulator.result}",
    "SITES=${jsonencode(var.sites)}",
    "INTERVAL_SECONDS=${var.simulator_interval_seconds}",
  ])

  networks_advanced {
    name = docker_network.site.name
  }

  depends_on = [postgresql_schema.sensors, postgresql_default_privileges.exporter_read]
}

resource "docker_container" "exporter" {
  name    = "onprem-s3-exporter"
  image   = docker_image.app.image_id
  restart = "unless-stopped"
  command = ["python", "-u", "exporter.py"]

  env = concat(local.db_env, [
    "PGUSER=${postgresql_role.exporter.name}",
    "PGPASSWORD=${random_password.exporter.result}",
    "AWS_CONFIG_FILE=/run/aws/config",
    "BUCKET_NAME=${local.cloud.data_bucket_name}",
    "S3_PREFIX=${local.onprem_prefix}",
    "INTERVAL_SECONDS=${var.export_interval_seconds}",
  ])

  # Certificate, key and AWS config are written into the container, not onto your disk.
  upload {
    file    = "/run/certs/exporter.pem"
    content = tls_locally_signed_cert.exporter.cert_pem
  }

  upload {
    file    = "/run/certs/exporter.key"
    content = tls_private_key.exporter.private_key_pem
  }

  upload {
    file    = "/run/aws/config"
    content = local.aws_config
  }

  networks_advanced {
    name = docker_network.site.name
  }

  depends_on = [postgresql_schema.export, postgresql_grant.exporter_schema_usage, aws_iam_role_policy.exporter]
}
