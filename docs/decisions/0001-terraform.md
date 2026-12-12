# 0001 – Terraform for this project

**Status:** accepted

## Context
At work I build AWS infrastructure with AWS CDK. Many cloud and platform roles ask for Terraform, which works across clouds and is the most widely used IaC tool. This project should show both that I can work with Terraform and that I understand the trade-offs between the two tools.

## Decision
Use Terraform, with:
- small modules with one job each (`secure-bucket`, `storage`, `ingestion`, `analytics`)
- one folder per environment (`envs/dev`, `envs/prod`) calling the same modules with different values
- S3 remote state with S3-native locking

## Consequences
- `envs/dev` and `envs/prod` contain similar `main.tf` files. That duplication is deliberate: each environment can be read on its own and differences are visible in review. Terragrunt or workspaces would remove it at the cost of more indirection.
- Terraform declares resources directly in HCL; CDK generates CloudFormation from a programming language. Writing the IAM policies by hand here made every permission explicit.

<!-- Add your own comparison once you've built it: what was easier or harder than in CDK, and when would you pick which? -->
