# 0004 – Hybrid integration with IAM Roles Anywhere instead of a VPN or access keys

**Status:** accepted

## Context
An on-prem site (simulated with Docker) must send data to the S3 data bucket. Options:

| Option | Trade-off |
|---|---|
| IAM user with access keys on the site | Long-lived secrets that can leak and must be rotated by hand |
| Site-to-Site VPN + private endpoints | Realistic for heavy traffic, but costs money every hour and needs a network team |
| **IAM Roles Anywhere** | Workload outside AWS gets temporary credentials by proving it holds a certificate from a trusted CA |

The data only flows outwards (site → S3) over HTTPS, so no inbound network path into the site is needed.

## Decision
- Use IAM Roles Anywhere. It is the certificate-based counterpart of the GitHub OIDC setup in ADR 0002: no stored keys, short-lived credentials.
- The site gets its own CA, created with Terraform's `tls` provider. AWS Private CA would cost several hundred dollars a month, which is not justified for a demo.
- The role's trust policy pins both the trust anchor (`aws:SourceArn`) and the certificate's common name (`aws:PrincipalTag/x509Subject/CN`), so another certificate from the same CA can't use this role.
- The on-prem configuration is applied locally, not by the pipeline, because the pipeline's runners can't reach the site.

## Consequences
- The CA private key and the client key end up in Terraform state. Acceptable here because the state bucket is private, encrypted and TLS-only. In production the CA key belongs in an HSM or AWS Private CA, and the client key should be generated on the site and never leave it (only a CSR is sent to the CA).
- Certificate renewal depends on running `terraform apply`. A production site would automate renewal, for example with cert-manager or a scheduled job.
- A firewall on a real site would need outbound HTTPS to `rolesanywhere.<region>.amazonaws.com`, S3 and Open-Meteo.
