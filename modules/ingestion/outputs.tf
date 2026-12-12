output "function_name" {
  description = "Name of the ingestion Lambda."
  value       = aws_lambda_function.ingest.function_name
}

output "alerts_topic_arn" {
  description = "SNS topic that receives alarm notifications."
  value       = aws_sns_topic.alerts.arn
}
