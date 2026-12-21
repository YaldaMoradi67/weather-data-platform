# Same state bucket as the cloud environments, separate key:
#   terraform init -backend-config="bucket=<state bucket from bootstrap>"
# This state contains the CA private key and database passwords. The bucket is
# private, encrypted and TLS-only; see docs/decisions/0004-hybrid-roles-anywhere.md.
terraform {
  backend "s3" {
    key          = "weather-platform/onprem/terraform.tfstate"
    region       = "eu-central-1"
    encrypt      = true
    use_lockfile = true
  }
}
