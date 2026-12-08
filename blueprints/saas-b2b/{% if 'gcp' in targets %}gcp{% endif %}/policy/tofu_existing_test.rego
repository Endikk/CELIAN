# Tests of S15 for the existing project path (tofu_existing.rego), run by
# `conftest verify`. Each case changes one thing in a valid root.
package tofu_existing

validation := [{"condition": "${var.x == null || can(regex(\"^[a-z]$\", var.x))}", "error_message": "bad"}]

valid := {
	"variable": {
		"existing_network": [{"type": "${string}", "default": null, "validation": validation}],
		"existing_cluster": [{"type": "${string}", "default": null, "validation": validation}],
		"existing_database_instance": [{"type": "${string}", "default": null, "validation": validation}],
		"existing_secrets": [{"type": "${bool}", "default": false}],
	},
	"data": {
		"google_compute_network": {"existing": [{"count": "${var.existing_network == null ? 0 : 1}"}]},
		"google_container_cluster": {"existing": [{"count": "${var.existing_cluster == null ? 0 : 1}"}]},
		"google_sql_database_instance": {"existing": [{"count": "${var.existing_database_instance == null ? 0 : 1}"}]},
		"google_secret_manager_secret": {
			"db_auth": [{"for_each": "${var.existing_secrets ? local.db_auth_secrets : {}}"}],
			"cache_auth": [{"count": "${var.existing_secrets ? 1 : 0}"}],
		},
	},
	"resource": {
		"google_compute_network": {"main": [{"count": "${var.existing_network == null ? 1 : 0}"}]},
		"google_container_cluster": {"main": [{"count": "${var.existing_cluster == null ? 1 : 0}"}]},
		"google_service_account": {"nodes": [{"count": "${var.existing_cluster == null ? 1 : 0}"}]},
		"google_project_iam_member": {"nodes": [{"count": "${var.existing_cluster == null ? 1 : 0}"}]},
		"google_sql_database_instance": {"main": [{"count": "${var.existing_database_instance == null ? 1 : 0}"}]},
		"google_secret_manager_secret": {
			"db_auth": [{"for_each": "${var.existing_secrets ? {} : local.db_auth_secrets}"}],
			"cache_auth": [{"count": "${var.existing_secrets ? 0 : 1}"}],
		},
	},
	"moved": [
		{"from": "${google_compute_network.main}", "to": "${google_compute_network.main[0]}"},
		{"from": "${google_container_cluster.main}", "to": "${google_container_cluster.main[0]}"},
		{"from": "${google_service_account.nodes}", "to": "${google_service_account.nodes[0]}"},
		{"from": "${google_project_iam_member.nodes}", "to": "${google_project_iam_member.nodes[0]}"},
		{"from": "${google_sql_database_instance.main}", "to": "${google_sql_database_instance.main[0]}"},
		{"from": "${google_secret_manager_secret.cache_auth}", "to": "${google_secret_manager_secret.cache_auth[0]}"},
	],
}

files(contents) := [{"path": "gcp/envs/prod/main.tf", "contents": contents}]

patched(ops) := files(json.patch(valid, ops))

set(path, value) := [{"op": "add", "path": path, "value": value}]

drop(path) := [{"op": "remove", "path": path}]

accepted(input_files) if {
	msgs := deny with input as input_files
	count(msgs) == 0
}

denied_with(input_files, fragment) if {
	msgs := deny with input as input_files
	some msg in msgs
	contains(msg, fragment)
}

test_s15_existing_accepts_a_valid_root if {
	accepted(files(valid))
}

test_s15_existing_rejects_a_missing_input if {
	denied_with(patched(drop("/variable/existing_cluster")), "no variable existing_cluster")
}

test_s15_existing_rejects_a_default_that_reuses if {
	denied_with(patched(set("/variable/existing_network/0/default", "shared-vpc")), "existing_network has a default")
}

test_s15_existing_rejects_secrets_reused_by_default if {
	denied_with(patched(set("/variable/existing_secrets/0/default", true)), "existing_secrets has a default")
}

test_s15_existing_rejects_a_name_without_validation if {
	denied_with(patched(drop("/variable/existing_database_instance/0/validation")), "existing_database_instance has no validation")
}

test_s15_existing_rejects_an_active_import_block if {
	denied_with(patched(set("/import", [{"to": "${google_compute_network.main[0]}", "id": "x"}])), "import block")
}

test_s15_existing_rejects_a_secret_value_read if {
	denied_with(patched(set("/data/google_secret_manager_secret_version", {"db": [{"secret": "x"}]})), "reads the value of a secret")
}

test_s15_existing_rejects_a_secret_value_read_by_access if {
	denied_with(patched(set("/data/google_secret_manager_secret_version_access", {"db": [{"secret": "x"}]})), "reads the value of a secret")
}

test_s15_existing_rejects_an_ungated_data_source if {
	denied_with(patched(drop("/data/google_compute_network/existing/0/count")), "data.google_compute_network.existing is not gated by var.existing_network")
}

test_s15_existing_rejects_an_ungated_resource if {
	denied_with(patched(drop("/resource/google_container_cluster/main/0/count")), "google_container_cluster.main is not gated by var.existing_cluster")
}

test_s15_existing_rejects_a_resource_gated_by_another_input if {
	denied_with(patched(set("/resource/google_sql_database_instance/main/0/count", "${var.existing_network == null ? 1 : 0}")), "google_sql_database_instance.main is not gated by var.existing_database_instance")
}

test_s15_existing_rejects_a_missing_moved_block if {
	denied_with(patched(drop("/moved/0")), "no moved block sends google_compute_network.main to google_compute_network.main[0]")
}
