output "state_bucket_name" {
  description = "Save as GitHub repository variable TF_STATE_BUCKET."
  value       = aws_s3_bucket.state.id
}

output "plan_role_arn" {
  description = "Save as GitHub repository variable PLAN_ROLE_ARN."
  value       = aws_iam_role.plan.arn
}

output "apply_role_arn" {
  description = "Save as GitHub repository variable APPLY_ROLE_ARN."
  value       = aws_iam_role.apply.arn
}
