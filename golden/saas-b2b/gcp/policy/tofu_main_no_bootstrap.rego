# S15: the main root of the gcp layer does not declare again what the
# bootstrap root creates (T162; ADR-008, question 1). The bootstrap exists
# before the main root and holds the state bucket, its key and the identity of
# the CI: a copy in the main root would be a second owner of the same object,
# and a bucket in its own state is the circular case the bootstrap exists to
# avoid.
#
# Input: the .tf files of the main root, given to `conftest test --combine`
# (research RS-18).
package tofu_main_no_bootstrap

tf_files contains file if {
	some file in input
	endswith(file.path, ".tf")
}

owned_by_bootstrap := {
	"google_iam_workload_identity_pool",
	"google_iam_workload_identity_pool_provider",
	"google_storage_bucket",
	"google_kms_key_ring",
	"google_kms_crypto_key",
}

deny contains msg if {
	some file in tf_files
	some type, named in object.get(file.contents, "resource", {})
	type in owned_by_bootstrap
	some name, _ in named
	msg := sprintf("S15 (T162; ADR-008, question 1): %s: %s.%s belongs to gcp/bootstrap/; the main root does not declare it again", [file.path, type, name])
}

deny contains msg if {
	some file in tf_files
	some name, _ in object.get(file.contents, ["resource", "google_service_account_key"], {})
	msg := sprintf("S15 (T162; ADR-008, condition 1): %s: google_service_account_key.%s; no service account key, the CI goes through the federation", [file.path, name])
}
