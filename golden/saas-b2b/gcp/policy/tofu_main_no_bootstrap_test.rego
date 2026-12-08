# Tests of S15 for the main root and the bootstrap (tofu_main_no_bootstrap.rego,
# T162), run by `conftest verify`. What the bootstrap root creates, the main
# root must not declare again.
package tofu_main_no_bootstrap

valid := {"resource": {
	"google_service_account": {"nodes": [{"account_id": "x-nodes"}]},
	"google_project_service": {"apis": [{"service": "iam.googleapis.com"}]},
}}

files(contents) := [{"path": "gcp/envs/prod/main.tf", "contents": contents}]

with_type(type) := files(json.patch(valid, [{"op": "add", "path": concat("/", ["/resource", type]), "value": {"x": [{}]}}]))

accepted(input_files) if {
	msgs := deny with input as input_files
	count(msgs) == 0
}

denied_with(input_files, fragment) if {
	msgs := deny with input as input_files
	some msg in msgs
	contains(msg, fragment)
}

test_s15_main_accepts_a_root_without_bootstrap_resources if {
	accepted(files(valid))
}

test_s15_main_rejects_a_workload_identity_pool if {
	denied_with(with_type("google_iam_workload_identity_pool"), "google_iam_workload_identity_pool.x belongs to gcp/bootstrap/")
}

test_s15_main_rejects_a_workload_identity_provider if {
	denied_with(with_type("google_iam_workload_identity_pool_provider"), "google_iam_workload_identity_pool_provider.x belongs to gcp/bootstrap/")
}

test_s15_main_rejects_a_state_bucket if {
	denied_with(with_type("google_storage_bucket"), "google_storage_bucket.x belongs to gcp/bootstrap/")
}

test_s15_main_rejects_a_key_ring if {
	denied_with(with_type("google_kms_key_ring"), "google_kms_key_ring.x belongs to gcp/bootstrap/")
}

test_s15_main_rejects_a_crypto_key if {
	denied_with(with_type("google_kms_crypto_key"), "google_kms_crypto_key.x belongs to gcp/bootstrap/")
}

test_s15_main_rejects_a_service_account_key if {
	denied_with(with_type("google_service_account_key"), "google_service_account_key.x")
}
