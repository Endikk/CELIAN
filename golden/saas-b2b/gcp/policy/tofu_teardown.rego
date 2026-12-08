# S15: the guard of the two-step teardown (spec 001, FR-011; ADR-008,
# condition 10; research RS-16). Four deletion protections hold the cluster
# and both instances: `deletion_protection` of the GKE cluster,
# `deletion_protection` and `settings.deletion_protection_enabled` of the
# Cloud SQL instance, `deletion_protection_enabled` of the Memorystore
# instance. They all read one variable, `deletion_protection`, which is true by
# default. This package keeps that arrangement: a protection written as a
# literal could not be lifted by the person who tears down, and a variable
# without its default, or one that accepts null, would turn it off by
# accident.
#
# What the HCL cannot show is a value given outside it: a tfvars file, a
# `-var` on a command line, a `TF_VAR_` in a workflow. The script of S15
# (gcp/tests/static/s15-tofu-policy.sh) reads the repository for those.
#
# Input: the files given to `conftest test --combine`, a list of objects with
# a `path` and the parsed `contents` (research RS-18). Only the .tf files are
# read.
package tofu_teardown

label(what) := sprintf("S15 (ADR-008, condition 10; %s)", [what])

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

variables contains {"path": file.path, "body": body} if {
	some file in tf_files
	some name, bodies in object.get(file.contents, "variable", {})
	name == "deletion_protection"
	some body in bodies
}

# The variable of the root. A module of gcp/modules/ declares its own, with
# the same type, default and nullable, and the root passes it (lot 7).
root_variables := {variable | some variable in variables; not contains(variable.path, "/modules/")}

blocks_of(type) := {block | some block in resources; block.type == type}

where(block) := sprintf("%s: %s.%s", [block.path, block.type, block.name])

# First body of nested block `key` of `body`, or an empty object.
first(body, key) := object.get(body, key, [{}])[0]

shown(value) := "not written" if value == null

shown(value) := sprintf("'%v'", [value]) if value != null

# The one way a protection is written.
reference := "${var.deletion_protection}"

# The variable: one block, a bool, true by default, never null.

deny contains msg if {
	count(tf_files) > 0
	count(root_variables) != 1
	msg := sprintf("%s: %d variable blocks named deletion_protection; the root has exactly one, read by every protection", [label("the variable"), count(root_variables)])
}

deny contains msg if {
	some variable in variables
	got := object.get(variable.body, "type", null)
	got != "${bool}"
	msg := sprintf("%s: %s: variable deletion_protection: type is %s; it must be written bool", [label("the variable"), variable.path, shown(got)])
}

deny contains msg if {
	some variable in variables
	got := object.get(variable.body, "default", null)
	got != true
	msg := sprintf("%s: %s: variable deletion_protection: default is %s; it must be written true, so that nobody lifts a protection by leaving a value out", [label("the variable"), variable.path, shown(got)])
}

deny contains msg if {
	some variable in variables
	got := object.get(variable.body, "nullable", null)
	got != false
	msg := sprintf("%s: %s: variable deletion_protection: nullable is %s; it must be written false, so that a null cannot replace the default", [label("the variable"), variable.path, shown(got)])
}

# The protections: the resource type, the nested block that holds the
# attribute ("" when it is in the resource itself), and the attribute.
protections := [
	{"type": "google_container_cluster", "block": "", "attribute": "deletion_protection"},
	{"type": "google_sql_database_instance", "block": "", "attribute": "deletion_protection"},
	{"type": "google_sql_database_instance", "block": "settings", "attribute": "deletion_protection_enabled"},
	{"type": "google_memorystore_instance", "block": "", "attribute": "deletion_protection_enabled"},
]

protection_value(resource, protection) := object.get(resource.body, protection.attribute, null) if protection.block == ""

protection_value(resource, protection) := object.get(first(resource.body, protection.block), protection.attribute, null) if protection.block != ""

deny contains msg if {
	some protection in protections
	some resource in blocks_of(protection.type)
	got := protection_value(resource, protection)
	got != reference
	msg := sprintf("%s: %s: %s is %s; it must be written %s", [label("the protections"), where(resource), protection.attribute, shown(got), reference])
}

# A module takes the protection from the variable of the root, never from a
# value written in the call (lot 7).
deny contains msg if {
	some file in tf_files
	some name, bodies in object.get(file.contents, "module", {})
	some body in bodies
	"deletion_protection" in object.keys(body)
	body.deletion_protection != reference
	msg := sprintf("%s: %s: module.%s passes deletion_protection as %s; it must pass %s", [label("the protections"), file.path, name, shown(body.deletion_protection), reference])
}
