# Failing case of S15 (EG-6): the state of another backend read into this root.
# package: tofu_untrusted_code
# expect: data.terraform_remote_state.other reads another state

data "terraform_remote_state" "other" {
  backend = "s3"
  config = {
    bucket = "someone-else"
    key    = "state"
  }
}
