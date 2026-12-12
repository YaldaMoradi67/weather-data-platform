output "database_name" {
  description = "Glue database to select in the Athena console."
  value       = aws_glue_catalog_database.this.name
}

output "workgroup_name" {
  description = "Athena workgroup to use for queries."
  value       = aws_athena_workgroup.this.name
}
