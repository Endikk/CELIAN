# Tests of S15 for the management rules of gcp/README.md (tofu_conventions.rego),
# run by `conftest verify`. A valid layout, written as conftest parses HCL: the
# environment root, one module, and the bootstrap root. Each case changes one
# thing in it.
package tofu_conventions

env_root := {
	"locals": [{
		"env": "prod",
		"name_prefix": "${var.name}-${local.env}",
		"labels": "${merge({\n    app        = var.name\n    env        = local.env\n    managed-by = \"opentofu\"\n  }, {\n    owner = var.owner\n  })}",
	}],
	"provider": {"google": [{"project": "${var.project_id}", "default_labels": "${local.labels}"}]},
	"module": {"cache": [{
		"source": "../../modules/cache",
		"name_prefix": "${local.name_prefix}",
		"labels": "${local.labels}",
	}]},
}

cache_module := {
	"locals": [{"labels": "${merge(var.labels, {\n    component = \"cache\"\n  })}"}],
	"resource": {"google_memorystore_instance": {"cache": [{
		"instance_id": "${var.name_prefix}-cache",
		"labels": "${local.labels}",
	}]}},
}

bootstrap_root := {
	"locals": [{
		"name_prefix": "${var.name}-${var.env}",
		"state_bucket": "${local.name_prefix}-state-${var.project_id}",
		"labels": "${merge({\n    app        = var.name\n    env        = var.env\n    managed-by = \"opentofu\"\n    component  = \"bootstrap\"\n  })}",
	}],
	"provider": {"google": [{"default_labels": "${local.labels}"}]},
	"resource": {
		"google_storage_bucket": {"state": [{"name": "${local.state_bucket}", "labels": "${local.labels}"}]},
		"google_kms_key_ring": {"state": [{"name": "${local.name_prefix}-state"}]},
	},
}

files(env, module, bootstrap) := [
	{"path": "gcp/envs/prod/main.tf", "contents": env},
	{"path": "gcp/modules/cache/main.tf", "contents": module},
	{"path": "gcp/bootstrap/state.tf", "contents": bootstrap},
]

valid := files(env_root, cache_module, bootstrap_root)

patch(doc, path, value) := json.patch(doc, [{"op": "add", "path": path, "value": value}])

drop(doc, path) := json.patch(doc, [{"op": "remove", "path": path}])

accepted(input_files) if {
	msgs := deny with input as input_files
	count(msgs) == 0
}

denied_with(input_files, text) if {
	msgs := deny with input as input_files
	some msg in msgs
	contains(msg, text)
}

test_valid_layout_is_accepted if {
	accepted(valid)
}

test_resource_without_labels_is_refused if {
	module := drop(cache_module, "/resource/google_memorystore_instance/cache/0/labels")
	denied_with(files(env_root, module, bootstrap_root), "google_memorystore_instance.cache: labels is not local.labels")
}

test_cloud_sql_without_user_labels_is_refused if {
	module := patch(cache_module, "/resource/google_sql_database_instance", {"main": [{"name": "${var.name_prefix}-database", "settings": [{}]}]})
	denied_with(files(env_root, module, bootstrap_root), "google_sql_database_instance.main: settings.user_labels is not local.labels")
}

test_module_labels_without_component_are_refused if {
	module := patch(cache_module, "/locals/0/labels", "${merge(var.labels, {})}")
	denied_with(files(env_root, module, bootstrap_root), "local.labels reads var.labels and adds no component")
}

test_root_labels_without_managed_by_are_refused if {
	env := patch(env_root, "/locals/0/labels", "${merge({\n    app = var.name\n    env = local.env\n  })}")
	denied_with(files(env, cache_module, bootstrap_root), "local.labels lacks managed-by = \"opentofu\"")
}

test_root_without_modules_needs_component if {
	bootstrap := patch(bootstrap_root, "/locals/0/labels", "${merge({\n    app        = var.name\n    env        = var.env\n    managed-by = \"opentofu\"\n  })}")
	denied_with([{"path": "gcp/bootstrap/state.tf", "contents": bootstrap}], "local.labels has no component, and no module adds it")
}

test_module_call_with_other_labels_is_refused if {
	env := patch(env_root, "/module/cache/0/labels", {"app": "x"})
	denied_with(files(env, cache_module, bootstrap_root), "module.cache passes labels")
}

test_module_call_with_other_prefix_is_refused if {
	env := patch(env_root, "/module/cache/0/name_prefix", "${var.name}")
	denied_with(files(env, cache_module, bootstrap_root), "module.cache passes name_prefix")
}

test_provider_without_default_labels_is_refused if {
	env := drop(env_root, "/provider/google/0/default_labels")
	denied_with(files(env, cache_module, bootstrap_root), "provider google has no default_labels = local.labels")
}

test_name_outside_the_rule_is_refused if {
	module := patch(cache_module, "/resource/google_memorystore_instance/cache/0/instance_id", "${var.name}-cache")
	denied_with(files(env_root, module, bootstrap_root), "instance_id is '${var.name}-cache', outside <projet>-<env>-<brique>")
}

test_name_through_a_local_is_resolved if {
	bootstrap := patch(bootstrap_root, "/locals/0/state_bucket", "${var.project_id}-tfstate")
	denied_with(files(env_root, cache_module, bootstrap), "name is '${var.project_id}-tfstate', outside <projet>-<env>-<brique>")
}

test_prefix_without_env_is_refused if {
	env := patch(env_root, "/locals/0/name_prefix", "${var.name}")
	denied_with(files(env, cache_module, bootstrap_root), "local.name_prefix is '${var.name}'")
}

test_long_env_is_refused if {
	env := patch(env_root, "/locals/0/env", "production")
	denied_with(files(env, cache_module, bootstrap_root), "local.env is 'production'")
}
