# S15: the management rules of the OpenTofu code of the gcp layer, written in
# gcp/README.md, "Règles de gestion" (lot 7, 2026-12-08):
# - names: <project>-<env>-<component>, from one prefix, local.name_prefix,
#   computed once by each root from var.name and its environment, and passed
#   to the modules as var.name_prefix;
# - labels: app, env, managed-by = "opentofu" and component on every resource
#   that takes labels. A root builds local.labels and gives it to the provider
#   (default_labels) and to its modules; a module adds component and writes
#   local.labels on each resource. Cloud SQL keeps its labels in
#   settings.user_labels, which default_labels does not reach.
#
# Input: the .tf files given to `conftest test --combine`, a list of objects
# with a `path` and the parsed `contents` (research RS-18): a root and the
# modules it calls, read together.
package tofu_conventions

label(what) := sprintf("S15 (gcp/README.md, règles de gestion; %s)", [what])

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

local_values contains {"path": file.path, "name": name, "value": value} if {
	some file in tf_files
	some block in object.get(file.contents, "locals", [])
	some name, value in block
}

module_calls contains {"path": file.path, "name": name, "body": body} if {
	some file in tf_files
	some name, bodies in object.get(file.contents, "module", {})
	some body in bodies
}

where(block) := sprintf("%s: %s.%s", [block.path, block.type, block.name])

first(body, key) := object.get(body, key, [{}])[0]

# The text of a value: conftest gives an expression as a string, and an
# object literal as an object.
text(value) := value if is_string(value)

text(value) := json.marshal(value) if not is_string(value)

# Labels. The resources that take labels in google 8.12.0 (attributes labels or
# resource_labels of the provider schema, read with `tofu providers schema` on
# 2026-12-08), and Cloud SQL, whose labels are settings.user_labels.
labelled := {
	"google_artifact_registry_repository": "labels",
	"google_compute_global_address": "labels",
	"google_container_cluster": "resource_labels",
	"google_gke_hub_feature": "labels",
	"google_kms_crypto_key": "labels",
	"google_memorystore_instance": "labels",
	"google_network_connectivity_service_connection_policy": "labels",
	"google_secret_manager_secret": "labels",
	"google_storage_bucket": "labels",
}

deny contains msg if {
	some type, key in labelled
	some block in resources
	block.type == type
	object.get(block.body, key, "") != "${local.labels}"
	msg := sprintf("%s: %s: %s is not local.labels; every resource that takes labels carries app, env, managed-by and component", [label("labels"), where(block), key])
}

deny contains msg if {
	some block in resources
	block.type == "google_sql_database_instance"
	object.get(first(block.body, "settings"), "user_labels", "") != "${local.labels}"
	msg := sprintf("%s: %s: settings.user_labels is not local.labels; every resource that takes labels carries app, env, managed-by and component", [label("labels"), where(block)])
}

labels_locals := {entry | some entry in local_values; entry.name == "labels"}

reads_module_labels(entry) if contains(text(entry.value), "var.labels")

holds_key(entry, key) if regex.match(sprintf(`(^|[\s{,"])%s"?\s*[=:]`, [key]), text(entry.value))

# A module: it adds component to the labels it receives.
deny contains msg if {
	some entry in labels_locals
	reads_module_labels(entry)
	not holds_key(entry, "component")
	msg := sprintf("%s: %s: local.labels reads var.labels and adds no component", [label("labels"), entry.path])
}

# A root: it builds the labels of the environment.
deny contains msg if {
	some entry in labels_locals
	not reads_module_labels(entry)
	some key in ["app", "env"]
	not holds_key(entry, key)
	msg := sprintf("%s: %s: local.labels lacks %s", [label("labels"), entry.path, key])
}

deny contains msg if {
	some entry in labels_locals
	not reads_module_labels(entry)
	not regex.match(`managed-by"?\s*[=:]\s*\\?"opentofu\\?"`, text(entry.value))
	msg := sprintf("%s: %s: local.labels lacks managed-by = \"opentofu\"", [label("labels"), entry.path])
}

# A root without modules writes component itself.
deny contains msg if {
	count(module_calls) == 0
	some entry in labels_locals
	not reads_module_labels(entry)
	not holds_key(entry, "component")
	msg := sprintf("%s: %s: local.labels has no component, and no module adds it", [label("labels"), entry.path])
}

# What a root passes to each of its modules.
module_inputs := {"labels": "${local.labels}", "name_prefix": "${local.name_prefix}"}

deny contains msg if {
	some call in module_calls
	some key, expected in module_inputs
	key in object.keys(call.body)
	call.body[key] != expected
	msg := sprintf("%s: %s: module.%s passes %s as '%v'; it must pass %s", [label("modules"), call.path, call.name, key, call.body[key], expected])
}

deny contains msg if {
	some file in tf_files
	some body in object.get(object.get(file.contents, "provider", {}), "google", [])
	object.get(body, "default_labels", "") != "${local.labels}"
	msg := sprintf("%s: %s: provider google has no default_labels = local.labels", [label("labels"), file.path])
}

# Names. The attribute that names each resource of the layer; the names that
# Google fixes (the fleet feature configmanagement, the quota preference) and
# the names inside a parent (the database and the user app, the key of a key
# ring, the provider of a pool) are not in the list.
named := {
	"google_artifact_registry_repository": "repository_id",
	"google_billing_budget": "display_name",
	"google_compute_global_address": "name",
	"google_compute_network": "name",
	"google_compute_subnetwork": "name",
	"google_container_cluster": "name",
	"google_iam_workload_identity_pool": "workload_identity_pool_id",
	"google_kms_key_ring": "name",
	"google_memorystore_instance": "instance_id",
	"google_network_connectivity_service_connection_policy": "name",
	"google_secret_manager_secret": "secret_id",
	"google_service_account": "account_id",
	"google_sql_database_instance": "name",
	"google_storage_bucket": "name",
}

# A name written "${local.<x>}" is read through that local.
resolved(value) := found if {
	matches := regex.find_all_string_submatch_n(`^\$\{local\.([A-Za-z0-9_]+)\}$`, value, 1)
	some entry in local_values
	entry.name == matches[0][1]
	found := text(entry.value)
}

resolved(value) := value if not regex.match(`^\$\{local\.[A-Za-z0-9_]+\}$`, value)

follows_rule(value) if regex.match(`^\$\{(var|local)\.name_prefix\}-[a-z]`, resolved(value))

deny contains msg if {
	some type, key in named
	some block in resources
	block.type == type
	value := text(object.get(block.body, key, ""))
	not follows_rule(value)
	msg := sprintf("%s: %s: %s is '%s', outside <projet>-<env>-<brique>; it starts with name_prefix", [label("names"), where(block), key, resolved(value)])
}

deny contains msg if {
	some entry in local_values
	entry.name == "name_prefix"
	not regex.match(`^\$\{var\.name\}-\$\{(var|local)\.env\}$`, text(entry.value))
	msg := sprintf("%s: %s: local.name_prefix is '%s'; it must be <name>-<env>, \"${var.name}-${local.env}\" or \"${var.name}-${var.env}\"", [label("names"), entry.path, text(entry.value)])
}

# The environment enters every name: short enough for the 30 characters of a
# service account id.
deny contains msg if {
	some entry in local_values
	entry.name == "env"
	not regex.match(`^[a-z][a-z0-9]{1,3}$`, text(entry.value))
	msg := sprintf("%s: %s: local.env is '%s'; 2 to 4 lower-case letters or digits, starting with a letter", [label("names"), entry.path, text(entry.value)])
}
