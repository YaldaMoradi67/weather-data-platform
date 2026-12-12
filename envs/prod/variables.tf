variable "aws_region" {
  description = "AWS region to deploy to."
  type        = string
  default     = "eu-central-1"
}

variable "environment" {
  description = "Environment name, used in resource names and tags."
  type        = string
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
  description = "How often ingestion runs."
  type        = string
  default     = "rate(1 hour)"
}

variable "schedule_enabled" {
  description = "Set to false to pause ingestion."
  type        = bool
  default     = true
}

variable "raw_retention_days" {
  description = "Days to keep raw data."
  type        = number
}

variable "force_destroy" {
  description = "Allow destroying non-empty buckets."
  type        = bool
  default     = false
}

variable "projection_start_date" {
  description = "First date Athena partition projection considers (yyyy-MM-dd)."
  type        = string
}

variable "alarm_email" {
  description = "Email for alarms. Set via TF_VAR_alarm_email (CI secret), never in a committed file."
  type        = string
  default     = null
  sensitive   = true
}
