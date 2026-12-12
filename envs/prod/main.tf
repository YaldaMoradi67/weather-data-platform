provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "aws-weather-data-platform"
      Environment = var.environment
      ManagedBy   = "terraform"
    }
  }
}

locals {
  name_prefix = "weather-${var.environment}"
}

module "storage" {
  source = "../../modules/storage"

  name_prefix        = local.name_prefix
  raw_retention_days = var.raw_retention_days
  force_destroy      = var.force_destroy
}

module "ingestion" {
  source = "../../modules/ingestion"

  name_prefix         = local.name_prefix
  source_dir          = "${path.root}/../../src/ingest"
  data_bucket_name    = module.storage.data_bucket_name
  data_bucket_arn     = module.storage.data_bucket_arn
  cities              = var.cities
  schedule_expression = var.schedule_expression
  schedule_enabled    = var.schedule_enabled
  alarm_email         = var.alarm_email
}

module "analytics" {
  source = "../../modules/analytics"

  name_prefix                = local.name_prefix
  data_bucket_name           = module.storage.data_bucket_name
  athena_results_bucket_name = module.storage.athena_results_bucket_name
  projection_start_date      = var.projection_start_date
}
