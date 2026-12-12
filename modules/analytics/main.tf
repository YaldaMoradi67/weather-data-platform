# Glue Data Catalog table over the raw JSON Lines files, queried with Athena.
# Partition projection computes the dt=YYYY-MM-DD partitions from the table settings,
# so no Glue crawler or MSCK REPAIR TABLE is needed.

locals {
  database_name = replace("${var.name_prefix}_weather", "-", "_")
  raw_location  = "s3://${var.data_bucket_name}/${var.raw_prefix}/"

  columns = [
    { name = "city", type = "string" },
    { name = "latitude", type = "double" },
    { name = "longitude", type = "double" },
    { name = "observed_at", type = "string" },
    { name = "ingested_at", type = "string" },
    { name = "temperature_c", type = "double" },
    { name = "relative_humidity_pct", type = "double" },
    { name = "precipitation_mm", type = "double" },
    { name = "wind_speed_kmh", type = "double" },
    { name = "weather_code", type = "int" },
  ]
}

resource "aws_glue_catalog_database" "this" {
  name        = local.database_name
  description = "Weather data ingested from Open-Meteo"
}

resource "aws_glue_catalog_table" "weather_raw" {
  name          = "weather_raw"
  database_name = aws_glue_catalog_database.this.name
  table_type    = "EXTERNAL_TABLE"

  parameters = {
    "classification"              = "json"
    "projection.enabled"          = "true"
    "projection.dt.type"          = "date"
    "projection.dt.format"        = "yyyy-MM-dd"
    "projection.dt.range"         = "${var.projection_start_date},NOW"
    "projection.dt.interval"      = "1"
    "projection.dt.interval.unit" = "DAYS"
    "storage.location.template"   = "${local.raw_location}dt=$${dt}/"
  }

  partition_keys {
    name = "dt"
    type = "string"
  }

  storage_descriptor {
    location      = local.raw_location
    input_format  = "org.apache.hadoop.mapred.TextInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.HiveIgnoreKeyTextOutputFormat"

    ser_de_info {
      serialization_library = "org.openx.data.jsonserde.JsonSerDe"
    }

    dynamic "columns" {
      for_each = local.columns
      content {
        name = columns.value.name
        type = columns.value.type
      }
    }
  }
}

resource "aws_athena_workgroup" "this" {
  name          = var.name_prefix
  force_destroy = true

  configuration {
    enforce_workgroup_configuration    = true
    publish_cloudwatch_metrics_enabled = true
    # Cost guard: cancel any query that would scan more than this.
    bytes_scanned_cutoff_per_query = var.bytes_scanned_cutoff_per_query

    result_configuration {
      output_location = "s3://${var.athena_results_bucket_name}/results/"

      encryption_configuration {
        encryption_option = "SSE_S3"
      }
    }
  }
}

resource "aws_athena_named_query" "daily_summary" {
  name        = "daily-summary-last-7-days"
  description = "Daily temperature, humidity and wind per city for the last 7 days"
  workgroup   = aws_athena_workgroup.this.id
  database    = aws_glue_catalog_database.this.name
  query       = <<-SQL
    SELECT
      dt,
      city,
      round(avg(temperature_c), 1)         AS avg_temp_c,
      min(temperature_c)                   AS min_temp_c,
      max(temperature_c)                   AS max_temp_c,
      round(avg(relative_humidity_pct), 0) AS avg_humidity_pct,
      max(wind_speed_kmh)                  AS max_wind_kmh,
      count(*)                             AS samples
    FROM weather_raw
    WHERE dt >= date_format(current_date - interval '7' day, '%Y-%m-%d')
    GROUP BY dt, city
    ORDER BY dt DESC, city
  SQL
}
