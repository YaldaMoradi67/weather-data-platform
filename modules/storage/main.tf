# Two private buckets with the same security baseline (see ../secure-bucket):
# one for raw data, one for Athena query results. Only the lifecycle rules differ.

module "data" {
  source = "../secure-bucket"

  bucket_prefix   = "${var.name_prefix}-data-"
  expire_prefix   = "raw/"
  expiration_days = var.raw_retention_days
  force_destroy   = var.force_destroy
}

module "athena_results" {
  source = "../secure-bucket"

  bucket_prefix   = "${var.name_prefix}-athena-results-"
  expiration_days = var.athena_results_retention_days
  force_destroy   = var.force_destroy
}
