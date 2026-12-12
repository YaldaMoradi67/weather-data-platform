# Unit tests: `terraform test` in this directory. No AWS account needed (mocked provider).

mock_provider "aws" {}

variables {
  bucket_prefix   = "test-data-"
  expire_prefix   = "raw/"
  expiration_days = 30
}

run "blocks_all_public_access" {
  command = plan

  assert {
    condition = alltrue([
      aws_s3_bucket_public_access_block.this.block_public_acls,
      aws_s3_bucket_public_access_block.this.block_public_policy,
      aws_s3_bucket_public_access_block.this.ignore_public_acls,
      aws_s3_bucket_public_access_block.this.restrict_public_buckets,
    ])
    error_message = "All four public access block settings must be true."
  }

  assert {
    condition     = aws_s3_bucket_ownership_controls.this.rule[0].object_ownership == "BucketOwnerEnforced"
    error_message = "ACLs must be disabled (BucketOwnerEnforced)."
  }
}

run "versioning_and_encryption_enabled" {
  command = plan

  assert {
    condition     = aws_s3_bucket_versioning.this.versioning_configuration[0].status == "Enabled"
    error_message = "Versioning must be enabled."
  }

  assert {
    condition = one([
      for r in aws_s3_bucket_server_side_encryption_configuration.this.rule :
      r.apply_server_side_encryption_by_default[0].sse_algorithm
    ]) == "AES256"
    error_message = "Default encryption must be SSE-S3."
  }
}

run "expiry_only_applies_to_prefix" {
  command = plan

  assert {
    condition = one([
      for r in aws_s3_bucket_lifecycle_configuration.this.rule : r.filter[0].prefix if r.id == "expire-objects"
    ]) == "raw/"
    error_message = "The expiry rule must only target the configured prefix."
  }
}

run "rejects_too_long_prefix" {
  command = plan

  variables {
    bucket_prefix = "this-prefix-is-much-too-long-for-an-s3-bucket-"
  }

  expect_failures = [var.bucket_prefix]
}
