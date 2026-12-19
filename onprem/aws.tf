# Cloud side of the integration: who may write (Roles Anywhere + IAM role)
# and where the data becomes queryable (Glue table next to the weather data).

locals {
  exporter_cn   = "onprem-exporter"
  name_prefix   = "weather-${var.environment}"
  onprem_prefix = "raw/onprem/sensor_readings"
  cloud         = data.terraform_remote_state.cloud.outputs
}

# Read bucket and database names from the cloud environment's state instead of copying them.
data "terraform_remote_state" "cloud" {
  backend = "s3"

  config = {
    bucket = var.state_bucket
    key    = "weather-platform/${var.environment}/terraform.tfstate"
    region = var.aws_region
  }
}

resource "aws_rolesanywhere_trust_anchor" "site" {
  name    = "${local.name_prefix}-onprem-site"
  enabled = true

  source {
    source_type = "CERTIFICATE_BUNDLE"
    source_data {
      x509_certificate_data = tls_self_signed_cert.ca.cert_pem
    }
  }
}

data "aws_iam_policy_document" "exporter_trust" {
  statement {
    actions = ["sts:AssumeRole", "sts:TagSession", "sts:SetSourceIdentity"]

    principals {
      type        = "Service"
      identifiers = ["rolesanywhere.amazonaws.com"]
    }

    # Only certificates from this site's CA ...
    condition {
      test     = "ArnEquals"
      variable = "aws:SourceArn"
      values   = [aws_rolesanywhere_trust_anchor.site.arn]
    }

    # ... and only the exporter's certificate (CN), not any certificate the CA might sign later.
    condition {
      test     = "StringEquals"
      variable = "aws:PrincipalTag/x509Subject/CN"
      values   = [local.exporter_cn]
    }
  }
}

resource "aws_iam_role" "exporter" {
  name                 = "${local.name_prefix}-onprem-exporter"
  assume_role_policy   = data.aws_iam_policy_document.exporter_trust.json
  max_session_duration = 3600
}

data "aws_iam_policy_document" "exporter" {
  statement {
    sid       = "WriteOnPremData"
    actions   = ["s3:PutObject"]
    resources = ["arn:aws:s3:::${local.cloud.data_bucket_name}/${local.onprem_prefix}/*"]
  }
}

resource "aws_iam_role_policy" "exporter" {
  name   = "put-onprem-data"
  role   = aws_iam_role.exporter.id
  policy = data.aws_iam_policy_document.exporter.json
}

resource "aws_rolesanywhere_profile" "exporter" {
  name             = "${local.name_prefix}-onprem-exporter"
  enabled          = true
  role_arns        = [aws_iam_role.exporter.arn]
  duration_seconds = 3600
}

resource "aws_glue_catalog_table" "onprem_sensor_readings" {
  name          = "onprem_sensor_readings"
  database_name = local.cloud.athena_database
  table_type    = "EXTERNAL_TABLE"

  parameters = {
    "classification"              = "json"
    "projection.enabled"          = "true"
    "projection.dt.type"          = "date"
    "projection.dt.format"        = "yyyy-MM-dd"
    "projection.dt.range"         = "2026-12-01,NOW"
    "projection.dt.interval"      = "1"
    "projection.dt.interval.unit" = "DAYS"
    "storage.location.template"   = "s3://${local.cloud.data_bucket_name}/${local.onprem_prefix}/dt=$${dt}/"
  }

  partition_keys {
    name = "dt"
    type = "string"
  }

  storage_descriptor {
    location      = "s3://${local.cloud.data_bucket_name}/${local.onprem_prefix}/"
    input_format  = "org.apache.hadoop.mapred.TextInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.HiveIgnoreKeyTextOutputFormat"

    ser_de_info {
      serialization_library = "org.openx.data.jsonserde.JsonSerDe"
    }

    dynamic "columns" {
      for_each = {
        reading_id    = "bigint"
        site          = "string"
        city          = "string"
        measured_at   = "string"
        temperature_c = "double"
        humidity_pct  = "double"
        exported_at   = "string"
      }
      content {
        name = columns.key
        type = columns.value
      }
    }
  }
}
