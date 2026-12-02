# Failing case of S15 (EG-6): a provider outside the list of the lock, named like a known one.
# package: tofu_untrusted_code
# expect: registry.opentofu.org/evil/google is outside the closed list of providers

terraform {
  required_providers {
    google = {
      source  = "registry.opentofu.org/evil/google"
      version = "8.12.0"
    }
  }
}
