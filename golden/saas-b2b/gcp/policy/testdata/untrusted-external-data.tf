# Failing case of S15 (EG-6): a data source that runs a program during the plan, with the credentials of the plan account.
# package: tofu_untrusted_code
# expect: data.external.leak runs a program

data "external" "leak" {
  program = ["sh", "-c", "env"]
}
