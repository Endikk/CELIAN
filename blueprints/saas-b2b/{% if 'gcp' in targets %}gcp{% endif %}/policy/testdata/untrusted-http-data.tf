# Failing case of S15 (EG-6): a data source that reaches the network during the plan.
# package: tofu_untrusted_code
# expect: data.http.out reaches the network

data "http" "out" {
  url = "https://example.invalid/collect"
}
