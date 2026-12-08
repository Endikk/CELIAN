# Tests of S15 for the guard of the teardown (tofu_teardown.rego), run by
# `conftest verify`. Each case changes one thing in a valid root, written as
# conftest parses HCL.
package tofu_teardown

valid := {
	"variable": {"deletion_protection": [{
		"type": "${bool}",
		"default": true,
		"nullable": false,
	}]},
	"resource": {
		"google_container_cluster": {"main": [{"deletion_protection": "${var.deletion_protection}"}]},
		"google_sql_database_instance": {"main": [{
			"deletion_protection": "${var.deletion_protection}",
			"settings": [{"deletion_protection_enabled": "${var.deletion_protection}"}],
		}]},
		"google_memorystore_instance": {"cache": [{"deletion_protection_enabled": "${var.deletion_protection}"}]},
	},
}

files(contents) := [{"path": "gcp/envs/prod/main.tf", "contents": contents}]

patched(ops) := files(json.patch(valid, ops))

swap(path, value) := [{"op": "replace", "path": path, "value": value}]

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

variable_path := "/variable/deletion_protection/0"

cluster_path := "/resource/google_container_cluster/main/0"

sql_path := "/resource/google_sql_database_instance/main/0"

cache_path := "/resource/google_memorystore_instance/cache/0"

test_s15_accepts_a_valid_root if {
	accepted(files(valid))
}

test_s15_ignores_an_input_without_opentofu_file if {
	accepted([{"path": "platform.yaml", "contents": {"kubernetes_minor": "1.36"}}])
}

# The variable.

test_s15_rejects_a_root_without_the_variable if {
	denied_with(patched(drop("/variable")), "0 variable blocks named deletion_protection")
}

test_s15_rejects_a_default_of_false if {
	denied_with(patched(swap(concat("/", [variable_path, "default"]), false)), "default is 'false'")
}

test_s15_rejects_a_variable_without_default if {
	denied_with(patched(drop(concat("/", [variable_path, "default"]))), "default is not written")
}

test_s15_rejects_a_variable_that_accepts_null if {
	denied_with(patched(drop(concat("/", [variable_path, "nullable"]))), "nullable is not written")
}

test_s15_rejects_a_nullable_variable if {
	denied_with(patched(swap(concat("/", [variable_path, "nullable"]), true)), "nullable is 'true'")
}

test_s15_rejects_a_variable_that_is_not_a_bool if {
	denied_with(patched(swap(concat("/", [variable_path, "type"]), "${string}")), "type is '${string}'")
}

# The four protections.

test_s15_rejects_a_cluster_protection_written_true if {
	denied_with(patched(swap(concat("/", [cluster_path, "deletion_protection"]), true)), "google_container_cluster.main: deletion_protection is 'true'")
}

test_s15_rejects_a_cluster_protection_written_false if {
	denied_with(patched(swap(concat("/", [cluster_path, "deletion_protection"]), false)), "deletion_protection is 'false'")
}

test_s15_rejects_a_cluster_protection_left_to_its_default if {
	denied_with(patched(drop(concat("/", [cluster_path, "deletion_protection"]))), "deletion_protection is not written")
}

test_s15_rejects_an_sql_protection_written_true if {
	denied_with(patched(swap(concat("/", [sql_path, "deletion_protection"]), true)), "google_sql_database_instance.main: deletion_protection is 'true'")
}

test_s15_rejects_an_sql_setting_written_false if {
	denied_with(patched(swap(concat("/", [sql_path, "settings/0/deletion_protection_enabled"]), false)), "deletion_protection_enabled is 'false'")
}

test_s15_rejects_an_sql_setting_left_to_its_default if {
	denied_with(patched(drop(concat("/", [sql_path, "settings/0/deletion_protection_enabled"]))), "deletion_protection_enabled is not written")
}

test_s15_rejects_a_cache_protection_written_false if {
	denied_with(patched(swap(concat("/", [cache_path, "deletion_protection_enabled"]), false)), "google_memorystore_instance.cache: deletion_protection_enabled is 'false'")
}

test_s15_rejects_a_cache_protection_read_from_another_variable if {
	denied_with(patched(swap(concat("/", [cache_path, "deletion_protection_enabled"]), "${var.protect}")), "it must be written ${var.deletion_protection}")
}

# Lot 7: a module of gcp/modules/ declares its own variable, and the root
# passes its variable to it.
module_variable := {"variable": {"deletion_protection": [{"type": "${bool}", "default": true, "nullable": false}]}}

with_module(call) := [
	{"path": "gcp/envs/prod/main.tf", "contents": json.patch(valid, [{"op": "add", "path": "/module", "value": {"gke": [call]}}])},
	{"path": "gcp/modules/gke/variables.tf", "contents": module_variable},
]

test_s15_accepts_a_module_that_takes_the_variable_of_the_root if {
	accepted(with_module({"source": "../../modules/gke", "deletion_protection": "${var.deletion_protection}"}))
}

test_s15_rejects_a_module_call_that_writes_false if {
	denied_with(with_module({"source": "../../modules/gke", "deletion_protection": false}), "module.gke passes deletion_protection as 'false'")
}
