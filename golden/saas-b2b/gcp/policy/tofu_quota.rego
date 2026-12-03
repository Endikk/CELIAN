# S15: the lowered quota of the gcp layer, as the HCL shows it without any
# cloud (spec 001, FR-011, T161; R-05, R-17). A budget alert caps nothing; a
# lowered quota is the one hard ceiling that these services allow (R-05). The
# root must carry it, on the project of the layer, in the region of the layer,
# at or below the ceiling written here.
#
# Input: the files given to `conftest test --combine`, a list of objects with
# a `path` and the parsed `contents` (research RS-18). Only the .tf files are
# read. Each refusal names R-05.
#
# One quota only: the vCPUs of Compute Engine in the region, the only quota
# whose id the documentation read gives (research RS-16, 2026-12-01).
package tofu_quota

# Ceiling of the demo profile, in vCPUs of the region. It is a proposal of
# the project team, not a value deduced from the code: the pods declare 0.06 vCPU in
# all (k8s/base, requests of api and front, one replica each) and the size of
# the nodes that Autopilot picks is not documented (research RS-16). The project team
# validates it at the GATE 2, with the budget (principle X).
max_regional_cpus := 8

label(topic) := sprintf("S15 (R-05; %s)", [topic])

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

preferences := blocks_of("google_cloud_quotas_quota_preference")

deny contains msg if {
	count(tf_files) > 0
	count(preferences) == 0
	msg := sprintf("%s: no google_cloud_quotas_quota_preference; nothing caps the vCPUs of the region, and R-05 has no other hard ceiling", [label("missing")])
}

deny contains msg if {
	count(preferences) > 1
	msg := sprintf("%s: %d google_cloud_quotas_quota_preference blocks; the demo profile lowers one quota", [label("count"), count(preferences)])
}

deny contains msg if {
	some preference in preferences
	some meta in ["count", "for_each"]
	meta in object.keys(preference.body)
	msg := sprintf("%s: %s: %s multiplies the quota; the root lowers one quota, written once", [label("count"), where(preference), meta])
}

# What the quota is: written out, never from a variable, so that the value is
# read here.
deny contains msg if {
	some preference in preferences
	object.get(preference.body, "service", "") != "compute.googleapis.com"
	msg := sprintf("%s: %s: service is not compute.googleapis.com, the only service whose quota id was verified", [label("service"), where(preference)])
}

deny contains msg if {
	some preference in preferences
	object.get(preference.body, "quota_id", "") != "CPUS-per-project-region"
	msg := sprintf("%s: %s: quota_id is not CPUS-per-project-region, the only quota id that the documentation gives", [label("quota id"), where(preference)])
}

# The scope: the project of the layer. A folder or an organization would lower
# the quota of every project under it.
deny contains msg if {
	some preference in preferences
	object.get(preference.body, "parent", "") != "projects/${var.project_id}"
	msg := sprintf("%s: %s: parent is not \"projects/${var.project_id}\"; a folder, an organization or another project would lower more than the demo project", [label("parent"), where(preference)])
}

# The dimension: the region of the layer. Without it the preference applies to
# every region.
deny contains msg if {
	some preference in preferences
	object.get(preference.body, "dimensions", {}) != {"region": "${var.region}"}
	msg := sprintf("%s: %s: dimensions is not { region = var.region }; a missing or other dimension lowers the quota elsewhere than in the region of the layer", [label("dimensions"), where(preference)])
}

# The value: a literal, from 1 to the ceiling.
preferred_value(preference) := object.get(first(preference.body, "quota_config"), "preferred_value", null)

deny contains msg if {
	some preference in preferences
	not is_number(preferred_value(preference))
	msg := sprintf("%s: %s: quota_config.preferred_value is not a literal number; it is read here, not from a variable", [label("value"), where(preference)])
}

deny contains msg if {
	some preference in preferences
	value := preferred_value(preference)
	is_number(value)
	value == -1
	msg := sprintf("%s: %s: preferred_value -1 means unlimited, which is the opposite of a ceiling", [label("value"), where(preference)])
}

deny contains msg if {
	some preference in preferences
	value := preferred_value(preference)
	is_number(value)
	value != -1
	value < 1
	msg := sprintf("%s: %s: preferred_value %v leaves no vCPU to the cluster, which could then add no node", [label("value"), where(preference), value])
}

deny contains msg if {
	some preference in preferences
	value := preferred_value(preference)
	is_number(value)
	value > max_regional_cpus
	msg := sprintf("%s: %s: preferred_value %v is above the ceiling of %d vCPUs of the demo profile", [label("value"), where(preference), value, max_regional_cpus])
}

# The safety checks: the decrease needs QUOTA_DECREASE_PERCENTAGE_TOO_HIGH
# ignored (the API refuses a drop of more than 10 percent otherwise), never
# QUOTA_DECREASE_BELOW_USAGE, which lets the quota fall under what runs.
deny contains msg if {
	some preference in preferences
	checks := object.get(preference.body, "ignore_safety_checks", "")
	is_string(checks)
	checks != ""
	checks != "QUOTA_DECREASE_PERCENTAGE_TOO_HIGH"
	msg := sprintf("%s: %s: ignore_safety_checks is '%v'; only QUOTA_DECREASE_PERCENTAGE_TOO_HIGH may be ignored, never QUOTA_DECREASE_BELOW_USAGE", [label("safety checks"), where(preference), checks])
}
