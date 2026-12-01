# Failing case of S15: a resource that gained a count and no moved block. A
# state written before the count would see its instance destroyed and
# created again at the next plan.
# package: tofu_existing
# expect: no moved block sends google_sql_database_instance.main to google_sql_database_instance.main[0]

resource "google_sql_database_instance" "main" {
  count = var.existing_database_instance == null ? 1 : 0
  name  = "demo"
}
