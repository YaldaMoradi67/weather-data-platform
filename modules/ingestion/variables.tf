variable "name_prefix" {
  description = "Prefix for resource names, e.g. weather-dev."
  type        = string
}

variable "source_dir" {
  description = "Directory with the Lambda source code."
  type        = string
}

variable "data_bucket_name" {
  description = "Bucket the Lambda writes to."
  type        = string
}

variable "data_bucket_arn" {
  description = "ARN of the bucket the Lambda writes to."
  type        = string
}

variable "raw_prefix" {
  description = "Key prefix for raw files, without leading or trailing slash."
  type        = string
  default     = "raw/weather"
}

variable "cities" {
  description = "Locations to fetch weather for."
  type = list(object({
    name      = string
    latitude  = number
    longitude = number
  }))

  validation {
    condition     = length(var.cities) > 0
    error_message = "Configure at least one city."
  }
}

variable "schedule_expression" {
  description = "EventBridge Scheduler expression, e.g. rate(1 hour)."
  type        = string
  default     = "rate(1 hour)"
}

variable "schedule_enabled" {
  description = "Pause ingestion without destroying anything by setting this to false."
  type        = bool
  default     = true
}

variable "log_retention_days" {
  description = "CloudWatch Logs retention for the Lambda."
  type        = number
  default     = 14
}

variable "alarm_email" {
  description = "Email for alarm notifications. null = no subscription."
  type        = string
  default     = null
}
