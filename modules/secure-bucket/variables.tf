variable "bucket_prefix" {
  description = "Bucket name prefix; AWS appends a unique suffix. Max 37 characters."
  type        = string

  validation {
    condition     = length(var.bucket_prefix) <= 37
    error_message = "bucket_prefix can be at most 37 characters."
  }
}

variable "expire_prefix" {
  description = "Only objects under this key prefix expire. Empty string = whole bucket."
  type        = string
  default     = ""
}

variable "expiration_days" {
  description = "Days after which current objects are deleted."
  type        = number

  validation {
    condition     = var.expiration_days >= 1
    error_message = "expiration_days must be at least 1."
  }
}

variable "force_destroy" {
  description = "Allow terraform destroy to delete a non-empty bucket. Use true only for dev."
  type        = bool
  default     = false
}
