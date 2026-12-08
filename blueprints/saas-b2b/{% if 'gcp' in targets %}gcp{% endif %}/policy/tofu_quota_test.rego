# Tests of S15 for the lowered quota (tofu_quota.rego), run by
# `conftest verify`. Each case changes one thing in a valid root, written as
# conftest parses HCL.
package tofu_quota

preference := {
	"parent": "projects/${var.project_id}",
	"name": "compute_googleapis_com-CPUS-per-project-region_${var.region}",
	"service": "compute.googleapis.com",
	"quota_id": "CPUS-per-project-region",
	"dimensions": {"region": "${var.region}"},
	"ignore_safety_checks": "QUOTA_DECREASE_PERCENTAGE_TOO_HIGH",
	"quota_config": [{"preferred_value": 8}],
}

valid := {"resource": {"google_cloud_quotas_quota_preference": {"cpus": [preference]}}}

files(contents) := [{"path": "gcp/envs/prod/main.tf", "contents": contents}]

# The valid root after the JSON patch operations ops.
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

pref := "/resource/google_cloud_quotas_quota_preference/cpus/0"

value_path := "/resource/google_cloud_quotas_quota_preference/cpus/0/quota_config/0/preferred_value"

test_s15_accepts_the_lowered_quota if {
	accepted(files(valid))
}

test_s15_accepts_a_value_below_the_ceiling if {
	accepted(patched(set(value_path, 4)))
}

test_s15_accepts_the_ceiling_itself if {
	accepted(patched(set(value_path, max_regional_cpus)))
}

test_s15_accepts_a_safety_check_left_out if {
	accepted(patched(drop(concat("", [pref, "/ignore_safety_checks"]))))
}

test_s15_ignores_an_input_without_opentofu_file if {
	accepted([{"path": "README.md", "contents": {}}])
}

test_s15_rejects_a_missing_quota if {
	denied_with(files({"resource": {}}), "no google_cloud_quotas_quota_preference")
}

test_s15_rejects_a_value_above_the_ceiling if {
	denied_with(patched(set(value_path, max_regional_cpus + 1)), "above the ceiling")
}

test_s15_rejects_an_unlimited_value if {
	denied_with(patched(set(value_path, -1)), "unlimited")
}

test_s15_rejects_a_value_of_zero if {
	denied_with(patched(set(value_path, 0)), "no vCPU")
}

test_s15_rejects_a_value_from_a_variable if {
	denied_with(patched(set(value_path, "${var.cpus}")), "not a literal")
}

test_s15_rejects_an_unwritten_value if {
	denied_with(patched(set(concat("", [pref, "/quota_config"]), [{}])), "not a literal")
}

test_s15_rejects_a_quota_on_a_folder if {
	denied_with(patched(set(concat("", [pref, "/parent"]), "folders/123")), "parent")
}

test_s15_rejects_a_quota_on_another_project if {
	denied_with(patched(set(concat("", [pref, "/parent"]), "projects/other")), "parent")
}

test_s15_rejects_a_quota_without_region if {
	denied_with(patched(drop(concat("", [pref, "/dimensions"]))), "dimensions")
}

test_s15_rejects_a_quota_on_a_literal_region if {
	denied_with(patched(set(concat("", [pref, "/dimensions"]), {"region": "us-east1"})), "dimensions")
}

test_s15_rejects_another_quota_id if {
	denied_with(patched(set(concat("", [pref, "/quota_id"]), "N2-CPUS-per-project-region")), "CPUS-per-project-region")
}

test_s15_rejects_another_service if {
	denied_with(patched(set(concat("", [pref, "/service"]), "container.googleapis.com")), "compute.googleapis.com")
}

test_s15_rejects_a_decrease_below_usage if {
	denied_with(patched(set(concat("", [pref, "/ignore_safety_checks"]), "QUOTA_DECREASE_BELOW_USAGE")), "QUOTA_DECREASE_BELOW_USAGE")
}

test_s15_rejects_both_safety_checks_ignored if {
	denied_with(patched(set(concat("", [pref, "/ignore_safety_checks"]), "QUOTA_DECREASE_BELOW_USAGE,QUOTA_DECREASE_PERCENTAGE_TOO_HIGH")), "QUOTA_DECREASE_BELOW_USAGE")
}

test_s15_rejects_a_second_quota if {
	denied_with(files({"resource": {"google_cloud_quotas_quota_preference": {"cpus": [preference], "again": [preference]}}}), "2 google_cloud_quotas_quota_preference")
}

test_s15_rejects_a_multiplied_quota if {
	denied_with(patched(set(concat("", [pref, "/for_each"]), "${toset([\"a\"])}")), "for_each")
}

test_s15_names_the_risk_in_each_message if {
	msgs := deny with input as patched(set(value_path, 99))
	count(msgs) > 0
	every msg in msgs {
		startswith(msg, "S15 (R-05")
	}
}
