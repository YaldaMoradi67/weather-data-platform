# The bucket name is passed at init time so it never has to be committed:
#   terraform init -backend-config="bucket=<state bucket from bootstrap>"
# use_lockfile = S3-native state locking (Terraform >= 1.10), no DynamoDB table needed.
terraform {
  backend "s3" {
    key          = "weather-platform/prod/terraform.tfstate"
    region       = "eu-central-1"
    encrypt      = true
    use_lockfile = true
  }
}
