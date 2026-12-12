variable "name_prefix" {
  description = "Prefix for resource names, e.g. weather-dev."
  type        = string
}

variable "raw_retention_days" {
  description = "Days to keep raw data before S3 deletes it."
  type        = number
}

variable "athena_results_retention_days" {
  description = "Days to keep Athena query results."
  type        = number
  default     = 7
}

variable "force_destroy" {
  description = "Allow terraform destroy to delete non-empty buckets. Use true only for dev."
  type        = bool
  default     = false
}
