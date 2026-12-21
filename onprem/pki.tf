# A small private CA for the site. IAM Roles Anywhere trusts this CA, and the
# exporter proves its identity with a certificate the CA signed. No AWS access
# keys exist anywhere on the site.

resource "tls_private_key" "ca" {
  algorithm   = "ECDSA"
  ecdsa_curve = "P256"
}

resource "tls_self_signed_cert" "ca" {
  private_key_pem       = tls_private_key.ca.private_key_pem
  is_ca_certificate     = true
  validity_period_hours = 8760 # 1 year

  subject {
    common_name  = "Weather Platform On-Prem Root CA"
    organization = "Weather Data Platform"
  }

  allowed_uses = ["cert_signing", "crl_signing"]
}

resource "tls_private_key" "exporter" {
  algorithm   = "ECDSA"
  ecdsa_curve = "P256"
}

resource "tls_cert_request" "exporter" {
  private_key_pem = tls_private_key.exporter.private_key_pem

  subject {
    common_name  = local.exporter_cn
    organization = "Weather Data Platform"
  }
}

resource "tls_locally_signed_cert" "exporter" {
  cert_request_pem      = tls_cert_request.exporter.cert_request_pem
  ca_private_key_pem    = tls_private_key.ca.private_key_pem
  ca_cert_pem           = tls_self_signed_cert.ca.cert_pem
  validity_period_hours = var.client_cert_validity_hours

  # terraform apply renews the certificate when less than 30 days are left.
  early_renewal_hours = 720

  allowed_uses = ["digital_signature", "client_auth"]
}
