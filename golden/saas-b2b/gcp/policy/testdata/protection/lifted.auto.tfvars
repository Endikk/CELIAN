# Failing case of S15 (protection inputs): a tfvars file that OpenTofu reads by
# itself would lift every protection at the next apply.
# expect: a tfvars file sets deletion_protection

deletion_protection = false
