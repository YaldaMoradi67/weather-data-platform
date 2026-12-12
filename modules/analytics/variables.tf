variable "name_prefix" {
  description = "Prefix for resource names, e.g. weather-dev."
  type        = string
}

variable "data_bucket_name" {
  description = "Bucket that holds the raw data."
  type        = string
}

variable "raw_prefix" {
  description = "Key prefix for raw files, without leading or trailing slash."
  type        = string
  default     = "raw/weather"
}

variable "athena_results_bucket_name" {
  description = "Bucket for Athena query results."
  type        = string
}

variable "projection_start_date" {
  description = "First date (yyyy-MM-dd) Athena partition projection considers."
  type        = string

  validation {
    condition     = can(regex("^\\d{4}-\\d{2}-\\d{2}$", var.projection_start_date))
    error_message = "projection_start_date must look like 2026-12-01."
  }
}

variable "bytes_scanned_cutoff_per_query" {
  description = "Athena cancels queries that would scan more than this many bytes."
  type        = number
  default     = 1073741824 # 1 GiB
}
