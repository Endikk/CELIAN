# Failing case of S15 (protection inputs): a resource that the package of the
# four protections does not know, written with its protection off.
# expect: a deletion protection is written false

resource "google_spanner_instance" "extra" {
  name                = "extra"
  deletion_protection = false
}
