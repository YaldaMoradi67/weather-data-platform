# Plans the whole dev stack against a mocked AWS provider: catches wiring mistakes
# between modules without an AWS account. Run with `terraform test` in envs/dev.

mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = {
      account_id = "123456789012"
    }
  }

  # Mocks return random strings by default; IAM resources need valid JSON.
  mock_data "aws_iam_policy_document" {
    defaults = {
      json = "{\"Version\":\"2012-10-17\",\"Statement\":[]}"
    }
  }

  # ...and resources that take an ARN need something shaped like one.
  mock_resource "aws_iam_role" {
    defaults = {
      arn = "arn:aws:iam::123456789012:role/mock"
    }
  }

  mock_resource "aws_lambda_function" {
    defaults = {
      arn = "arn:aws:lambda:eu-central-1:123456789012:function:mock"
    }
  }

  mock_resource "aws_sns_topic" {
    defaults = {
      arn = "arn:aws:sns:eu-central-1:123456789012:mock"
    }
  }

  mock_resource "aws_s3_bucket" {
    defaults = {
      arn = "arn:aws:s3:::mock-bucket"
    }
  }

  mock_resource "aws_cloudwatch_log_group" {
    defaults = {
      arn = "arn:aws:logs:eu-central-1:123456789012:log-group:mock"
    }
  }
}

run "dev_stack_plans" {
  command = plan

  assert {
    condition     = output.lambda_function_name == "weather-dev-ingest"
    error_message = "Unexpected Lambda name."
  }

  assert {
    condition     = output.athena_database == "weather_dev_weather"
    error_message = "Glue database names may not contain hyphens."
  }

  assert {
    condition     = output.athena_workgroup == "weather-dev"
    error_message = "Unexpected Athena workgroup name."
  }
}

run "rejects_empty_city_list" {
  command = plan

  variables {
    cities = []
  }

  expect_failures = [var.cities]
}
