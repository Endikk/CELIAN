# Failing case of S15: a data source that reads the value of a secret. The
# value would land in the state, in clear (ADR-008, condition 3).
# package: tofu_existing
# expect: reads the value of a secret

data "google_secret_manager_secret_version" "db_auth" {
  secret = "demo-db-auth-password"
}
