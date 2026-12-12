output "data_bucket_name" {
  description = "Name of the raw data bucket."
  value       = module.data.id
}

output "data_bucket_arn" {
  description = "ARN of the raw data bucket."
  value       = module.data.arn
}

output "athena_results_bucket_name" {
  description = "Name of the Athena results bucket."
  value       = module.athena_results.id
}
