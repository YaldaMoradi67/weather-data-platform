output "trust_anchor_arn" {
  description = "IAM Roles Anywhere trust anchor for this site."
  value       = aws_rolesanywhere_trust_anchor.site.arn
}

output "exporter_role_arn" {
  description = "Role the exporter assumes with its certificate."
  value       = aws_iam_role.exporter.arn
}

output "client_cert_expires" {
  description = "When the exporter's certificate expires (renewed by terraform apply 30 days before)."
  value       = tls_locally_signed_cert.exporter.validity_end_time
}

output "athena_table" {
  description = "Query the exported data in Athena."
  value       = "${local.cloud.athena_database}.${aws_glue_catalog_table.onprem_sensor_readings.name}"
}

output "postgres_admin_password" {
  description = "For psql -h 127.0.0.1 -p <port> -U postgres sensors. Show with: terraform output -raw postgres_admin_password"
  value       = random_password.postgres_admin.result
  sensitive   = true
}
