# S15: what the bootstrap root of the gcp layer must show in its HCL, without
# any cloud (T162; ADR-008, question 1 and condition 1; R-19). The root runs
# once, with the rights of the user, and creates what the other roots read
# before they exist: the APIs, the bucket of the state, the Cloud KMS key that
# encrypts it, and the identity of the CI, a federation without any key onto a
# read-only account that runs the plan on pull requests.
#
# Input: the .tf files of the bootstrap root, given to
# `conftest test --combine` (research RS-18). Each refusal names its subject.
package tofu_bootstrap

label := "S15 (T162; ADR-008, question 1; R-19)"

tf_files contains file if {
	some file in input
	endswith(file.path, ".tf")
}

resources contains {"path": file.path, "type": type, "name": name, "body": body} if {
	some file in tf_files
	some type, named in object.get(file.contents, "resource", {})
	some name, bodies in named
	some body in bodies
}

blocks_of(type) := {block | some block in resources; block.type == type}

where(block) := sprintf("%s: %s.%s", [block.path, block.type, block.name])

first(body, key) := object.get(body, key, [{}])[0]

# Every string of the files, wherever it sits: a local, a default, an attribute.
strings_of(file) := {value | walk(file.contents, [_, value]); is_string(value)}

all_strings := {value | some file in tf_files; some value in strings_of(file)}

# The federation. The plan job names an environment, the token carries it, and
# the provider checks it with the numeric ids and the event. Same shape as the
# condition 1 of ADR-008 for the main root, with one event, pull_request, and
# the environment claim in place of the ref: on a pull request the ref is
# refs/pull/<n>/merge, a value that no branch rule can pin.

required_claims := ["assertion.repository_id", "assertion.repository_owner_id", "assertion.environment", "assertion.event_name"]

providers := blocks_of("google_iam_workload_identity_pool_provider")

condition_of(provider) := object.get(provider.body, "attribute_condition", "")

checks_claim(condition, claim) if {
	escaped := replace(claim, ".", `\.`)
	regex.match(sprintf(`(^|[^A-Za-z0-9_.])%s\s*==`, [escaped]), condition)
}

deny contains msg if {
	count(tf_files) > 0
	count(providers) == 0
	msg := sprintf("%s: the root holds no google_iam_workload_identity_pool_provider; the CI has no federation", [label])
}

deny contains msg if {
	some provider in providers
	some claim in required_claims
	not checks_claim(condition_of(provider), claim)
	msg := sprintf("%s: %s: attribute_condition does not check %s", [label, where(provider), claim])
}

deny contains msg if {
	some provider in providers
	regex.match(`assertion\.repository(_owner)?([^_A-Za-z0-9]|$)`, condition_of(provider))
	msg := sprintf("%s: %s: attribute_condition filters on a name (repository or repository_owner); use the numeric *_id claims", [label, where(provider)])
}

# An OR would let its last term open the federation alone.
deny contains msg if {
	some provider in providers
	contains(condition_of(provider), "||")
	msg := sprintf("%s: %s: attribute_condition holds an OR (||); every claim is joined by &&", [label, where(provider)])
}

event_literals(condition) := [match[1] |
	some match in regex.find_all_string_submatch_n(`assertion\.event_name\s*==\s*['"]([^'"]*)['"]`, condition, -1)
]

deny contains msg if {
	some provider in providers
	condition := condition_of(provider)
	checks_claim(condition, "assertion.event_name")
	not "pull_request" in event_literals(condition)
	msg := sprintf("%s: %s: assertion.event_name must be 'pull_request' in attribute_condition", [label, where(provider)])
}

deny contains msg if {
	some provider in providers
	some event in event_literals(condition_of(provider))
	event != "pull_request"
	msg := sprintf("%s: %s: assertion.event_name must be 'pull_request' in attribute_condition, found '%s'", [label, where(provider), event])
}

variable_validated(name) if {
	some file in tf_files
	some body in object.get(file.contents, ["variable", name], [])
	count(object.get(body, "validation", [])) > 0
}

deny contains msg if {
	some provider in providers
	some match in regex.find_all_string_submatch_n(`var\.([A-Za-z0-9_-]+)`, condition_of(provider), -1)
	not variable_validated(match[1])
	msg := sprintf("%s: %s: variable %s, interpolated in attribute_condition, has no validation block", [label, where(provider), match[1]])
}

members(body) := {member |
	some member in array.concat([object.get(body, "member", "")], object.get(body, "members", []))
	is_string(member)
	member != ""
}

deny contains msg if {
	some block in resources
	some member in members(block.body)
	contains(member, "principalSet://")
	not contains(member, "/attribute.repository_id/")
	msg := sprintf("%s: %s: principalSet %s is not bound to attribute.repository_id", [label, where(block), member])
}

deny contains msg if {
	some key in blocks_of("google_service_account_key")
	msg := sprintf("%s: %s: no service account key; the CI goes through the federation", [label, where(key)])
}

# Roles: a closed list. The plan account reads, it never writes. A role joins
# this list by a reviewed change of this file, never by a variable alone: the
# variable plan_reader_extra_roles is checked for its shape below, and each
# value it takes is refused again by the regular expression of its validation.
allowed_roles := {
	"roles/artifactregistry.reader",
	"roles/cloudkms.cryptoKeyEncrypterDecrypter",
	"roles/cloudsql.viewer",
	"roles/container.viewer",
	"roles/gkehub.viewer",
	"roles/iam.workloadIdentityUser",
	"roles/memorystore.viewer",
	"roles/secretmanager.viewer",
	"roles/servicenetworking.viewer",
	"roles/serviceusage.serviceUsageViewer",
	"roles/storage.objectViewer",
}

# Every role named in a string, whether the string is a role alone or an
# expression that holds a list of them: conftest parses toset(concat([...], x))
# as one template string.
deny contains msg if {
	some file in tf_files
	some value in strings_of(file)
	some role in regex.find_n(`roles/[A-Za-z0-9._]+`, value, -1)
	not role in allowed_roles
	msg := sprintf("%s: %s: %s is outside the closed list of read roles of the plan account (allowed_roles of gcp/policy/tofu_bootstrap.rego)", [label, file.path, role])
}

extra_roles_variable := [body |
	some file in tf_files
	some body in object.get(file.contents, ["variable", "plan_reader_extra_roles"], [])
]

deny contains msg if {
	some body in extra_roles_variable
	object.get(body, "default", null) != []
	msg := sprintf("%s: plan_reader_extra_roles default must be [] (a role comes by the variable of the user, never by a default)", [label])
}

deny contains msg if {
	some body in extra_roles_variable
	count(object.get(body, "validation", [])) == 0
	msg := sprintf("%s: plan_reader_extra_roles has no validation block that keeps write roles out", [label])
}

# State bucket. The state holds the secrets that the provider returns, and the
# bucket outlives the stack: it is created once and never removed by accident.

buckets := blocks_of("google_storage_bucket")

deny contains msg if {
	count(tf_files) > 0
	count(buckets) == 0
	msg := sprintf("%s: the root holds no google_storage_bucket; the state has no bucket", [label])
}

deny contains msg if {
	some bucket in buckets
	not first(bucket.body, "versioning").enabled
	msg := sprintf("%s: %s: versioning.enabled must be true; an earlier state is the way back from a bad apply", [label, where(bucket)])
}

deny contains msg if {
	some bucket in buckets
	object.get(bucket.body, "uniform_bucket_level_access", false) != true
	msg := sprintf("%s: %s: uniform_bucket_level_access must be true; IAM alone decides who reads the state", [label, where(bucket)])
}

deny contains msg if {
	some bucket in buckets
	object.get(bucket.body, "public_access_prevention", "") != "enforced"
	msg := sprintf("%s: %s: public_access_prevention must be \"enforced\"", [label, where(bucket)])
}

deny contains msg if {
	some bucket in buckets
	object.get(bucket.body, "force_destroy", false) == true
	msg := sprintf("%s: %s: force_destroy must not be true; a destroy would delete every state", [label, where(bucket)])
}

# Versioning keeps every version with no limit by default, each billed. A rule
# that deletes the archived versions beyond a number caps that.
deletes_old_versions(bucket) if {
	some rule in object.get(bucket.body, "lifecycle_rule", [])
	first(rule, "action").type == "Delete"
	condition := first(rule, "condition")
	object.get(condition, "num_newer_versions", 0) > 0
}

deny contains msg if {
	some bucket in buckets
	not deletes_old_versions(bucket)
	msg := sprintf("%s: %s: no lifecycle_rule deletes old versions (action Delete, num_newer_versions above 0); versions would pile up and bill", [label, where(bucket)])
}

# Soft delete is written out, so that its retention (or its absence) is a
# decision of this file and not the default of the service.
deny contains msg if {
	some bucket in buckets
	count(object.get(bucket.body, "soft_delete_policy", [])) == 0
	msg := sprintf("%s: %s: soft_delete_policy is not written out; the provider would keep the value of the service", [label, where(bucket)])
}

# Key ring, key and bucket carry prevent_destroy: a Cloud KMS key cannot be
# deleted, and a lost key makes every state and plan unreadable (ADR-008,
# consequences).
guarded_types := ["google_storage_bucket", "google_kms_key_ring", "google_kms_crypto_key"]

deny contains msg if {
	some type in guarded_types
	some block in blocks_of(type)
	object.get(first(block.body, "lifecycle"), "prevent_destroy", false) != true
	msg := sprintf("%s: %s: lifecycle.prevent_destroy must be true", [label, where(block)])
}

keys := blocks_of("google_kms_crypto_key")

deny contains msg if {
	count(tf_files) > 0
	count(keys) == 0
	msg := sprintf("%s: the root holds no google_kms_crypto_key; the state has no key", [label])
}

deny contains msg if {
	some key in keys
	object.get(key.body, "rotation_period", "") == ""
	msg := sprintf("%s: %s: rotation_period is not written; the key must rotate", [label, where(key)])
}

# The root keeps its own state on disk: the bucket it would need is the one it
# creates. A backend block would make the first apply impossible.
deny contains msg if {
	some file in tf_files
	some settings in object.get(file.contents, "terraform", [])
	count(object.get(settings, "backend", [])) > 0
	msg := sprintf("%s: %s: the root declares a backend; its state stays local, because the bucket is created by this root", [label, file.path])
}

# APIs. The root enables what its own resources use, and Cloud KMS for the
# key that the other roots read before they run.
required_apis := [
	"cloudkms.googleapis.com",
	"cloudresourcemanager.googleapis.com",
	"iam.googleapis.com",
	"iamcredentials.googleapis.com",
	"storage.googleapis.com",
	"sts.googleapis.com",
]

deny contains msg if {
	count(tf_files) > 0
	some api in required_apis
	not api in all_strings
	msg := sprintf("%s: API %s is not enabled by the root (google_project_service)", [label, api])
}

deny contains msg if {
	some service in blocks_of("google_project_service")
	object.get(service.body, "disable_on_destroy", null) != false
	msg := sprintf("%s: %s: disable_on_destroy must be written false; other resources of the project may use the API", [label, where(service)])
}
