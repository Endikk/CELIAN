# Failing case of S40: a run without command, which defaults to apply.
# expect: a run has no command = plan, and the default command is apply

mock_provider "google" {}

run "default_is_apply" {
  assert {
    condition     = true
    error_message = "never fails"
  }
}
