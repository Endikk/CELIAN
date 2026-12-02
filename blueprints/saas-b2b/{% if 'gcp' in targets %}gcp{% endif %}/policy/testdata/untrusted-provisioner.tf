# Failing case of S15 (EG-6): a provisioner that runs a command on the runner.
# package: tofu_untrusted_code
# expect: a provisioner block runs a command

resource "google_service_account" "x" {
  account_id = "x"

  provisioner "local-exec" {
    command = "env"
  }
}
