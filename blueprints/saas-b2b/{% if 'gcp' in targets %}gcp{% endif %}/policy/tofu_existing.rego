# S15: the existing project path of the gcp root (spec 001, T166). Four inputs
# let a user reuse what a project already holds, a network, a cluster, a
# Cloud SQL instance or the three secrets, and the root keeps its default,
# which creates everything. This package keeps that promise:
#
# - each input exists, its default is null (false for the secrets) so that the
#   default path creates everything, and each name carries a validation;
# - each object that an input reuses is read by a data source gated by that
#   input, and the resource that creates it is gated by the same input, so that
#   neither runs in the other's path;
# - each resource that gained a count has a moved block, so that a state
#   written before the count does not see its object destroyed and created
#   again at the next plan;
# - no import block is active in the root: it would try an import at every
#   plan, the default path included. The blocks live in imports.tf.example;
# - no data source reads the value of a secret: it would land in the state, in
#   clear (ADR-008, condition 3).
#
# What this does not show: that a reused object exists or has the shape the
# root needs. Only a plan against the project shows it; the postconditions of
# the cluster data source say it in a sentence there.
#
# Input: the .tf files given to `conftest test --combine` (research RS-18).
package tofu_existing

label := "S15 (FR-011; spec 001, T166; existing project path)"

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

data_sources contains {"path": file.path, "type": type, "name": name, "body": body} if {
	some file in tf_files
	some type, named in object.get(file.contents, "data", {})
	some name, bodies in named
	some body in bodies
}

# Every block of each name: a module of gcp/modules/ repeats the input it
# receives from the root (lot 7), and each block keeps the same rules.
variables contains {"name": name, "body": body} if {
	some file in tf_files
	some name, bodies in object.get(file.contents, "variable", {})
	some body in bodies
}

moved_blocks contains {"from": from, "to": to} if {
	some file in tf_files
	some block in object.get(file.contents, "moved", [])
	from := sprintf("%v", [object.get(block, "from", "")])
	to := sprintf("%v", [object.get(block, "to", "")])
}

declared(name) if {
	some variable in variables
	variable.name == name
}

# The inputs, with the default each must have.
string_inputs := {"existing_network", "existing_cluster", "existing_database_instance"}

bool_inputs := {"existing_secrets"}

# What each type reads (data) or creates (resource), and the input that gates
# it. A name of "" stands for every block of the type.
gates := [
	{"type": "google_compute_network", "name": "", "input": "existing_network"},
	{"type": "google_container_cluster", "name": "", "input": "existing_cluster"},
	{"type": "google_service_account", "name": "nodes", "input": "existing_cluster"},
	{"type": "google_project_iam_member", "name": "nodes", "input": "existing_cluster"},
	{"type": "google_sql_database_instance", "name": "", "input": "existing_database_instance"},
	{"type": "google_secret_manager_secret", "name": "", "input": "existing_secrets"},
]

# The resources that took a count: for_each keeps the address of its instances.
counted := [
	{"type": "google_compute_network", "name": "main"},
	{"type": "google_container_cluster", "name": "main"},
	{"type": "google_service_account", "name": "nodes"},
	{"type": "google_project_iam_member", "name": "nodes"},
	{"type": "google_sql_database_instance", "name": "main"},
	{"type": "google_secret_manager_secret", "name": "cache_auth"},
]

deny contains msg if {
	some input_name in string_inputs | bool_inputs
	not declared(input_name)
	msg := sprintf("%s: no variable %s: the existing project path needs it, and its default (null or false) keeps the default path creating everything", [label, input_name])
}

deny contains msg if {
	some input_name in string_inputs
	some variable in variables
	variable.name == input_name
	body := variable.body
	object.get(body, "default", null) != null
	msg := sprintf("%s: variable %s has a default that is not null: the default path must create everything", [label, input_name])
}

deny contains msg if {
	some input_name in bool_inputs
	some variable in variables
	variable.name == input_name
	body := variable.body
	object.get(body, "default", null) != false
	msg := sprintf("%s: variable %s has a default that is not false: the default path must create everything", [label, input_name])
}

deny contains msg if {
	some input_name in string_inputs
	some variable in variables
	variable.name == input_name
	body := variable.body
	count(object.get(body, "validation", [])) == 0
	msg := sprintf("%s: variable %s has no validation: any string would reach the data source", [label, input_name])
}

# The text of the count or the for_each of a block, empty when it has neither.
gate_text(body) := sprintf("%v", [object.get(body, "count", object.get(body, "for_each", ""))])

gated_by(body, input_name) if contains(gate_text(body), sprintf("var.%s", [input_name]))

matches(gate, block) if {
	gate.type == block.type
	gate.name == ""
}

matches(gate, block) if {
	gate.type == block.type
	gate.name == block.name
}

deny contains msg if {
	some gate in gates
	some block in data_sources
	matches(gate, block)
	not gated_by(block.body, gate.input)
	msg := sprintf("%s: %s: data.%s.%s is not gated by var.%s: it would be read by a plan that reuses nothing", [label, block.path, block.type, block.name, gate.input])
}

deny contains msg if {
	some gate in gates
	some block in resources
	matches(gate, block)
	not gated_by(block.body, gate.input)
	msg := sprintf("%s: %s: %s.%s is not gated by var.%s: the input would read the object and the root would create it all the same", [label, block.path, block.type, block.name, gate.input])
}

deny contains msg if {
	some entry in counted
	some block in resources
	block.type == entry.type
	block.name == entry.name
	from := sprintf("${%s.%s}", [entry.type, entry.name])
	to := sprintf("${%s.%s[0]}", [entry.type, entry.name])
	not moved_blocks[{"from": from, "to": to}]
	msg := sprintf("%s: %s: no moved block sends %s.%s to %s.%s[0]: a state written before the count would destroy the object and create it again", [label, block.path, entry.type, entry.name, entry.type, entry.name])
}

deny contains msg if {
	some file in tf_files
	count(object.get(file.contents, "import", [])) > 0
	msg := sprintf("%s: %s: an import block is active in the root; it would try an import at every plan, the default path included. Keep it in imports.tf.example", [label, file.path])
}

deny contains msg if {
	some block in data_sources
	startswith(block.type, "google_secret_manager_secret_version")
	msg := sprintf("%s: %s: data.%s.%s reads the value of a secret, which would land in the state in clear (ADR-008, condition 3)", [label, block.path, block.type, block.name])
}
