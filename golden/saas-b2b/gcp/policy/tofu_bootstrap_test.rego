# Tests of S15 for the bootstrap root (tofu_bootstrap.rego, T162), run by
# `conftest verify`. Each case changes one thing in a valid root, written as
# conftest parses HCL.
package tofu_bootstrap

validated := [{"validation": [{"condition": "${can(regex(\"^[0-9]+$\", var.x))}"}]}]

required_apis := [
	"cloudkms.googleapis.com",
	"cloudresourcemanager.googleapis.com",
	"iam.googleapis.com",
	"iamcredentials.googleapis.com",
	"storage.googleapis.com",
	"sts.googleapis.com",
]

bucket := {
	"uniform_bucket_level_access": true,
	"public_access_prevention": "enforced",
	"force_destroy": false,
	"versioning": [{"enabled": true}],
	"lifecycle_rule": [{
		"action": [{"type": "Delete"}],
		"condition": [{"num_newer_versions": 30, "with_state": "ARCHIVED"}],
	}],
	"soft_delete_policy": [{"retention_duration_seconds": 0}],
	"lifecycle": [{"prevent_destroy": true}],
}

valid := {
	"locals": [{
		"services": required_apis,
		"plan_reader_roles": ["roles/container.viewer", "roles/cloudsql.viewer", "roles/secretmanager.viewer"],
	}],
	"variable": {
		"repo_id": validated,
		"owner_id": validated,
		"environment": validated,
		"plan_reader_extra_roles": [{
			"default": [],
			"validation": [{"condition": "${alltrue([for r in var.plan_reader_extra_roles : can(regex(\"^roles/[A-Za-z.]+$\", r))])}"}],
		}],
	},
	"resource": {
		"google_project_service": {"apis": [{"for_each": "${toset(local.services)}", "disable_on_destroy": false}]},
		"google_storage_bucket": {"state": [bucket]},
		"google_kms_key_ring": {"state": [{"lifecycle": [{"prevent_destroy": true}]}]},
		"google_kms_crypto_key": {"state": [{"rotation_period": "7776000s", "lifecycle": [{"prevent_destroy": true}]}]},
		"google_iam_workload_identity_pool_provider": {"github": [{"attribute_condition": "assertion.repository_id == '${var.repo_id}' && assertion.repository_owner_id == '${var.owner_id}' && assertion.environment == '${var.environment}' && assertion.event_name == 'pull_request'"}]},
		"google_service_account_iam_member": {"federation": [{"role": "roles/iam.workloadIdentityUser", "member": "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.ci.name}/attribute.repository_id/${var.repo_id}"}]},
		"google_storage_bucket_iam_member": {"state_reader": [{"role": "roles/storage.objectViewer", "member": "serviceAccount:${google_service_account.plan.email}"}]},
		"google_kms_crypto_key_iam_member": {"state_key": [{"role": "roles/cloudkms.cryptoKeyEncrypterDecrypter", "member": "serviceAccount:${google_service_account.plan.email}"}]},
	},
}

files(contents) := [{"path": "gcp/bootstrap/main.tf", "contents": contents}]

patched(ops) := files(json.patch(valid, ops))

set(path, value) := [{"op": "add", "path": path, "value": value}]

drop(path) := [{"op": "remove", "path": path}]

swap(path, value) := [{"op": "replace", "path": path, "value": value}]

accepted(input_files) if {
	msgs := deny with input as input_files
	count(msgs) == 0
}

denied_with(input_files, fragment) if {
	msgs := deny with input as input_files
	some msg in msgs
	contains(msg, fragment)
}

condition_path := "/resource/google_iam_workload_identity_pool_provider/github/0/attribute_condition"

bucket_path := "/resource/google_storage_bucket/state/0"

test_s15_bootstrap_accepts_a_valid_root if {
	accepted(files(valid))
}

test_s15_bootstrap_ignores_an_input_without_opentofu_file if {
	accepted([{"path": "platform.yaml", "contents": {"kubernetes_minor": "1.36"}}])
}

# Federation.

test_s15_bootstrap_rejects_a_condition_without_environment if {
	denied_with(
		patched(swap(condition_path, "assertion.repository_id == '1' && assertion.repository_owner_id == '2' && assertion.event_name == 'pull_request'")),
		"attribute_condition does not check assertion.environment",
	)
}

test_s15_bootstrap_rejects_a_condition_without_owner_id if {
	denied_with(
		patched(swap(condition_path, "assertion.repository_id == '1' && assertion.environment == 'gcp-plan' && assertion.event_name == 'pull_request'")),
		"attribute_condition does not check assertion.repository_owner_id",
	)
}

test_s15_bootstrap_rejects_a_push_event if {
	denied_with(
		patched(swap(condition_path, "assertion.repository_id == '1' && assertion.repository_owner_id == '2' && assertion.environment == 'gcp-plan' && assertion.event_name == 'push'")),
		"assertion.event_name must be 'pull_request'",
	)
}

test_s15_bootstrap_rejects_an_or_in_the_condition if {
	denied_with(
		patched(swap(condition_path, "assertion.repository_id == '1' && assertion.repository_owner_id == '2' && assertion.environment == 'gcp-plan' && assertion.event_name == 'pull_request' || true")),
		"attribute_condition holds an OR",
	)
}

test_s15_bootstrap_rejects_a_filter_on_a_name if {
	denied_with(
		patched(swap(condition_path, "assertion.repository_owner == 'me' && assertion.repository_id == '1' && assertion.repository_owner_id == '2' && assertion.environment == 'gcp-plan' && assertion.event_name == 'pull_request'")),
		"filters on a name",
	)
}

test_s15_bootstrap_rejects_a_variable_without_validation if {
	denied_with(
		patched(swap("/variable/environment", [{"type": "string"}])),
		"variable environment, interpolated in attribute_condition, has no validation block",
	)
}

test_s15_bootstrap_rejects_a_principal_set_on_a_name if {
	denied_with(
		patched(swap("/resource/google_service_account_iam_member/federation/0/member", "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.ci.name}/attribute.repository/me/x")),
		"is not bound to attribute.repository_id",
	)
}

test_s15_bootstrap_rejects_a_service_account_key if {
	denied_with(
		patched(set("/resource/google_service_account_key", {"ci": [{}]})),
		"no service account key",
	)
}

test_s15_bootstrap_rejects_a_root_without_federation if {
	denied_with(
		patched(drop("/resource/google_iam_workload_identity_pool_provider")),
		"holds no google_iam_workload_identity_pool_provider",
	)
}

# Roles: a closed list of read roles.

test_s15_bootstrap_rejects_an_editor_role_in_a_local if {
	denied_with(
		patched(set("/locals/0/plan_reader_roles/0", "roles/editor")),
		"roles/editor is outside the closed list of read roles",
	)
}

test_s15_bootstrap_rejects_an_admin_role_on_the_bucket if {
	denied_with(
		patched(swap("/resource/google_storage_bucket_iam_member/state_reader/0/role", "roles/storage.admin")),
		"roles/storage.admin is outside the closed list of read roles",
	)
}

test_s15_bootstrap_rejects_a_write_default_in_the_extra_roles if {
	denied_with(
		patched(swap("/variable/plan_reader_extra_roles/0/default", ["roles/owner"])),
		"plan_reader_extra_roles default must be []",
	)
}

test_s15_bootstrap_rejects_extra_roles_without_validation if {
	denied_with(
		patched(drop("/variable/plan_reader_extra_roles/0/validation")),
		"plan_reader_extra_roles has no validation block",
	)
}

# State bucket.

test_s15_bootstrap_rejects_a_bucket_without_versioning if {
	denied_with(
		patched(swap(concat("/", [bucket_path, "versioning"]), [{"enabled": false}])),
		"versioning.enabled must be true",
	)
}

test_s15_bootstrap_rejects_a_bucket_without_uniform_access if {
	denied_with(
		patched(swap(concat("/", [bucket_path, "uniform_bucket_level_access"]), false)),
		"uniform_bucket_level_access must be true",
	)
}

test_s15_bootstrap_rejects_a_bucket_open_to_public_access if {
	denied_with(
		patched(swap(concat("/", [bucket_path, "public_access_prevention"]), "inherited")),
		"public_access_prevention must be \"enforced\"",
	)
}

test_s15_bootstrap_rejects_force_destroy if {
	denied_with(
		patched(swap(concat("/", [bucket_path, "force_destroy"]), true)),
		"force_destroy must not be true",
	)
}

test_s15_bootstrap_rejects_a_bucket_that_can_be_destroyed if {
	denied_with(
		patched(drop(concat("/", [bucket_path, "lifecycle"]))),
		"lifecycle.prevent_destroy must be true",
	)
}

test_s15_bootstrap_rejects_a_bucket_without_version_cap if {
	denied_with(
		patched(drop(concat("/", [bucket_path, "lifecycle_rule"]))),
		"no lifecycle_rule deletes old versions",
	)
}

test_s15_bootstrap_rejects_a_bucket_with_implicit_soft_delete if {
	denied_with(
		patched(drop(concat("/", [bucket_path, "soft_delete_policy"]))),
		"soft_delete_policy is not written out",
	)
}

test_s15_bootstrap_rejects_a_root_without_bucket if {
	denied_with(
		patched(drop("/resource/google_storage_bucket")),
		"holds no google_storage_bucket",
	)
}

# KMS key.

test_s15_bootstrap_rejects_a_key_without_rotation if {
	denied_with(
		patched(drop("/resource/google_kms_crypto_key/state/0/rotation_period")),
		"rotation_period is not written",
	)
}

test_s15_bootstrap_rejects_a_key_that_can_be_destroyed if {
	denied_with(
		patched(drop("/resource/google_kms_crypto_key/state/0/lifecycle")),
		"lifecycle.prevent_destroy must be true",
	)
}

test_s15_bootstrap_rejects_a_key_ring_that_can_be_destroyed if {
	denied_with(
		patched(drop("/resource/google_kms_key_ring/state/0/lifecycle")),
		"lifecycle.prevent_destroy must be true",
	)
}

test_s15_bootstrap_rejects_a_root_without_key if {
	denied_with(
		patched(drop("/resource/google_kms_crypto_key")),
		"holds no google_kms_crypto_key",
	)
}

# State of the root itself: local.

test_s15_bootstrap_rejects_a_remote_backend if {
	denied_with(
		patched(set("/terraform", [{"backend": [{"gcs": {"prefix": "bootstrap"}}]}])),
		"declares a backend",
	)
}

# APIs.

test_s15_bootstrap_rejects_a_missing_kms_api if {
	denied_with(
		patched(swap("/locals/0/services", ["iam.googleapis.com"])),
		"API cloudkms.googleapis.com is not enabled",
	)
}

test_s15_bootstrap_rejects_a_missing_storage_api if {
	denied_with(
		patched(swap("/locals/0/services", ["cloudkms.googleapis.com"])),
		"API storage.googleapis.com is not enabled",
	)
}

test_s15_bootstrap_rejects_disable_on_destroy_left_implicit if {
	denied_with(
		patched(drop("/resource/google_project_service/apis/0/disable_on_destroy")),
		"disable_on_destroy must be written false",
	)
}
