variable "aws_region" {
  description = "AWS region of the cloud platform."
  type        = string
  default     = "eu-central-1"
}

variable "environment" {
  description = "Cloud environment the site exports to (dev or prod)."
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "prod"], var.environment)
    error_message = "environment must be dev or prod."
  }
}

variable "state_bucket" {
  description = "Terraform state bucket from bootstrap; used to read the cloud environment's outputs."
  type        = string
}

variable "docker_host" {
  description = "Docker daemon socket."
  type        = string
  default     = "unix:///var/run/docker.sock"
}

variable "postgres_port" {
  description = "Port on 127.0.0.1 where Postgres is published (5433 avoids clashing with a local Postgres)."
  type        = number
  default     = 5433
}

variable "sites" {
  description = "Simulated on-prem sensor sites. offset_c = how much warmer the rooftop sensor reads than Open-Meteo."
  type = list(object({
    site      = string
    city      = string
    latitude  = number
    longitude = number
    offset_c  = number
  }))
  default = [
    { site = "Office Muenchen", city = "Muenchen", latitude = 48.1374, longitude = 11.5755, offset_c = 1.2 },
    { site = "Warehouse Augsburg", city = "Augsburg", latitude = 48.3705, longitude = 10.8978, offset_c = -0.4 },
    { site = "Plant Ingolstadt", city = "Ingolstadt", latitude = 48.7665, longitude = 11.4258, offset_c = 0.6 },
  ]

  validation {
    condition     = length(var.sites) > 0 && length(var.sites) == length(distinct([for s in var.sites : s.site]))
    error_message = "Configure at least one site; site names must be unique."
  }
}

variable "simulator_interval_seconds" {
  description = "How often each site records a reading."
  type        = number
  default     = 300
}

variable "export_interval_seconds" {
  description = "How often new readings are exported to S3."
  type        = number
  default     = 300
}

variable "client_cert_validity_hours" {
  description = "Lifetime of the exporter's client certificate."
  type        = number
  default     = 2160 # 90 days
}
