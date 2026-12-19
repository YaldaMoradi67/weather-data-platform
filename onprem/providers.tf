# One configuration, five providers: the on-prem site (Docker, PostgreSQL),
# its PKI (tls, random) and the cloud side it connects to (aws).

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "weather-data-platform"
      Environment = var.environment
      Component   = "onprem-integration"
      ManagedBy   = "terraform"
    }
  }
}

# Docker Desktop on macOS. If /var/run/docker.sock does not exist on your Mac,
# set docker_host = "unix:///Users/<you>/.docker/run/docker.sock".
provider "docker" {
  host = var.docker_host
}

# Connects to the Postgres container through the port published on localhost.
# The provider connects lazily, so the container is created before the first connection.
provider "postgresql" {
  host            = "127.0.0.1"
  port            = var.postgres_port
  username        = "postgres"
  password        = random_password.postgres_admin.result
  sslmode         = "disable" # local container only; a real site would use TLS here
  connect_timeout = 15
  superuser       = true
}
