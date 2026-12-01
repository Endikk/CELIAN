# Failing case of S15 (EG-6): a resource of a provider that the lock does not hold.
# package: tofu_untrusted_code
# expect: null_resource.x belongs to a provider outside the closed list

resource "null_resource" "x" {}
