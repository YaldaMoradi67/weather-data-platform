# Database, roles and permissions on the site's Postgres, managed like any other infrastructure.
# Every postgresql_* resource depends on the container so Terraform only connects once it is healthy.

resource "random_password" "postgres_admin" {
  length  = 32
  special = false
}

resource "random_password" "simulator" {
  length  = 32
  special = false
}

resource "random_password" "exporter" {
  length  = 32
  special = false
}

resource "postgresql_database" "sensors" {
  name       = "sensors"
  depends_on = [docker_container.postgres]
}

# The sensor application: owns and writes the readings.
resource "postgresql_role" "simulator" {
  name       = "sensor_app"
  login      = true
  password   = random_password.simulator.result
  depends_on = [docker_container.postgres]
}

# The export job: may only read the readings, and keeps its own watermark.
resource "postgresql_role" "exporter" {
  name       = "s3_exporter"
  login      = true
  password   = random_password.exporter.result
  depends_on = [docker_container.postgres]
}

resource "postgresql_schema" "sensors" {
  name     = "sensors"
  database = postgresql_database.sensors.name
  owner    = postgresql_role.simulator.name
}

resource "postgresql_schema" "export" {
  name     = "export"
  database = postgresql_database.sensors.name
  owner    = postgresql_role.exporter.name
}

resource "postgresql_grant" "exporter_schema_usage" {
  database    = postgresql_database.sensors.name
  role        = postgresql_role.exporter.name
  schema      = postgresql_schema.sensors.name
  object_type = "schema"
  privileges  = ["USAGE"]
}

# Tables the application creates later are readable by the exporter automatically.
resource "postgresql_default_privileges" "exporter_read" {
  database    = postgresql_database.sensors.name
  role        = postgresql_role.exporter.name
  schema      = postgresql_schema.sensors.name
  owner       = postgresql_role.simulator.name
  object_type = "table"
  privileges  = ["SELECT"]
}
