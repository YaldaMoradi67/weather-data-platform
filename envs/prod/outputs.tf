output "data_bucket_name" {
  description = "Raw data bucket."
  value       = module.storage.data_bucket_name
}

output "lambda_function_name" {
  description = "Invoke it manually with: aws lambda invoke --function-name <name> out.json"
  value       = module.ingestion.function_name
}

output "athena_database" {
  description = "Glue database to select in Athena."
  value       = module.analytics.database_name
}

output "athena_workgroup" {
  description = "Athena workgroup to run queries in."
  value       = module.analytics.workgroup_name
}
