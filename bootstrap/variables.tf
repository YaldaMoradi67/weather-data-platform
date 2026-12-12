variable "aws_region" {
  description = "AWS region for the state bucket."
  type        = string
  default     = "eu-central-1"
}

variable "github_repository" {
  description = "GitHub repository allowed to assume the roles, as owner/name."
  type        = string

  validation {
    condition     = can(regex("^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", var.github_repository))
    error_message = "Use the form owner/repository."
  }
}

variable "github_environments" {
  description = "GitHub environments whose jobs may use the apply role."
  type        = list(string)
  default     = ["dev", "prod"]
}

variable "managed_role_prefix" {
  description = "The apply role may only manage IAM roles whose names start with this."
  type        = string
  default     = "weather-"
}

variable "create_oidc_provider" {
  description = "Set to false if the GitHub OIDC provider already exists in this AWS account."
  type        = bool
  default     = true
}
