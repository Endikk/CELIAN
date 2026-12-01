# Failing case of S40: a real provider block in a test file.
# expect: a real provider block; every provider of a test is a mock_provider

provider "google" {
  project = "any-project"
}

run "plans" {
  command = plan
}
