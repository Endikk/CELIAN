# Failing case of S40: a run that applies.
# expect: command = apply, which creates what it plans

mock_provider "google" {}

run "applies" {
  command = apply
}
