# Tests of S21 (platform_values.rego), run by `conftest verify`.
package platform_values

valid_values := {"kubernetes_minor": "1.36", "postgres_major": "18", "cache_engine_line": "9.1"}

combined(path, contents) := [{"path": path, "contents": contents}]

accepted(files) if {
	msgs := deny with input as files
	count(msgs) == 0
}

denied_with(files, fragment) if {
	msgs := deny with input as files
	some msg in msgs
	contains(msg, fragment)
}

test_s21_accepts_both_values_as_strings if {
	accepted(combined("platform.yaml", valid_values))
}

test_s21_accepts_platform_yaml_under_a_folder if {
	accepted(combined("project/platform.yaml", valid_values))
}

test_s21_rejects_an_input_without_platform_yaml if {
	denied_with(combined("other.yaml", valid_values), "platform.yaml is missing")
}

test_s21_rejects_an_empty_input if {
	denied_with([], "platform.yaml is missing")
}

test_s21_does_not_take_a_similar_name_for_platform_yaml if {
	denied_with(combined("my-platform.yaml", valid_values), "platform.yaml is missing")
}

test_s21_rejects_two_platform_files if {
	files := [
		{"path": "platform.yaml", "contents": valid_values},
		{"path": "local/platform.yaml", "contents": valid_values},
	]
	denied_with(files, "2 files named platform.yaml")
}

test_s21_rejects_a_file_that_is_not_a_mapping if {
	denied_with(combined("platform.yaml", ["1.36", "18"]), "must be a mapping")
}

test_s21_rejects_a_missing_kubernetes_minor if {
	denied_with(combined("platform.yaml", {"postgres_major": "18"}), "has no kubernetes_minor key")
}

test_s21_rejects_a_missing_postgres_major if {
	denied_with(combined("platform.yaml", {"kubernetes_minor": "1.36"}), "has no postgres_major key")
}

test_s21_rejects_an_empty_value if {
	denied_with(combined("platform.yaml", {"kubernetes_minor": null, "postgres_major": "18"}), "has no kubernetes_minor key")
}

test_s21_rejects_a_minor_read_as_a_number if {
	denied_with(combined("platform.yaml", {"kubernetes_minor": 1.36, "postgres_major": "18"}), "kubernetes_minor in platform.yaml must be a quoted string")
}

test_s21_rejects_a_major_read_as_a_number if {
	denied_with(combined("platform.yaml", {"kubernetes_minor": "1.36", "postgres_major": 18}), "postgres_major in platform.yaml must be a quoted string")
}

test_s21_rejects_a_minor_with_a_patch_number if {
	denied_with(combined("platform.yaml", {"kubernetes_minor": "1.36.4", "postgres_major": "18"}), "kubernetes_minor in platform.yaml is '1.36.4'")
}

test_s21_rejects_a_minor_with_a_prefix if {
	denied_with(combined("platform.yaml", {"kubernetes_minor": "v1.36", "postgres_major": "18"}), "kubernetes_minor in platform.yaml is 'v1.36'")
}

test_s21_rejects_a_major_with_a_minor if {
	denied_with(combined("platform.yaml", {"kubernetes_minor": "1.36", "postgres_major": "18.7"}), "postgres_major in platform.yaml is '18.7'")
}

test_s21_names_its_requirements_in_each_message if {
	files := combined("platform.yaml", {"kubernetes_minor": 1.36})
	msgs := deny with input as files
	count(msgs) == 3
	every msg in msgs {
		startswith(msg, "S21 (FR-010, FR-017;")
	}
}

# The kind configuration of the local layer (T041).

with_kind(images) := [
	{"path": "platform.yaml", "contents": valid_values},
	{"path": "local/kind/cluster.yaml", "contents": {"nodes": [{"role": "control-plane", "image": image} | some image in images]}},
]

test_s21_accepts_a_node_image_on_the_platform_minor if {
	accepted(with_kind([node_image("v1.36.4")]))
}

test_s21_accepts_two_nodes_on_the_platform_minor if {
	accepted(with_kind([node_image("v1.36.4"), node_image("v1.36.5")]))
}

test_s21_rejects_a_node_image_on_another_minor if {
	denied_with(with_kind([node_image("v1.37.0")]), "nodes[0].image in local/kind/cluster.yaml runs Kubernetes 1.37, platform.yaml says kubernetes_minor 1.36")
}

test_s21_rejects_the_second_node_on_another_minor if {
	denied_with(with_kind([node_image("v1.36.4"), node_image("v1.35.8")]), "nodes[1].image")
}

test_s21_rejects_a_node_image_without_a_version_tag if {
	denied_with(with_kind(["kindest/node:latest"]), "has no vX.Y.Z tag to compare with kubernetes_minor")
}

test_s21_rejects_a_node_without_image if {
	files := [
		{"path": "platform.yaml", "contents": valid_values},
		{"path": "local/kind/cluster.yaml", "contents": {"nodes": [{"role": "control-plane"}]}},
	]
	denied_with(files, "has no vX.Y.Z tag to compare with kubernetes_minor, found null")
}

test_s21_does_not_take_a_minor_prefix_for_the_minor if {
	denied_with(with_kind([node_image("v1.361.0")]), "runs Kubernetes 1.361")
}

# OpenTofu layer (T105).

reads_platform := {"platform": `${yamldecode(file("${path.module}/../../../platform.yaml"))}`}

tofu_root(locals, cluster_version, database_version) := {
	"locals": [locals],
	"resource": {
		"a_cluster": {"main": [{"min_master_version": cluster_version}]},
		"a_database": {"main": [{"database_version": database_version}]},
	},
}

with_tofu(contents) := [
	{"path": "platform.yaml", "contents": valid_values},
	{"path": "gcp/envs/prod/main.tf", "contents": contents},
]

# The Kubernetes minor is read from platform.yaml by a local. The Postgres
# major is a literal that must equal platform.yaml: Trivy does not resolve a
# computed value, and skips its Cloud SQL checks on it.
test_s21_accepts_a_layer_that_reads_platform_yaml if {
	accepted(with_tofu(tofu_root(reads_platform, "${local.platform.kubernetes_minor}", "POSTGRES_18")))
}

test_s21_accepts_any_name_for_the_local if {
	shared := {"shared": reads_platform.platform}
	accepted(with_tofu(tofu_root(shared, "${local.shared.kubernetes_minor}", "POSTGRES_18")))
}

test_s21_rejects_a_layer_that_does_not_read_platform_yaml if {
	other := {"platform": `${yamldecode(file("${path.module}/platform.yaml"))}`}
	denied_with(with_tofu(tofu_root(other, "${local.platform.kubernetes_minor}", "POSTGRES_18")), "the OpenTofu layer does not read platform.yaml")
}

test_s21_rejects_a_literal_kubernetes_minor if {
	denied_with(with_tofu(tofu_root(reads_platform, "1.36", "POSTGRES_18")), "a_cluster.main.min_master_version is '1.36'")
}

test_s21_rejects_a_computed_postgres_major if {
	denied_with(with_tofu(tofu_root(reads_platform, "${local.platform.kubernetes_minor}", "POSTGRES_${local.platform.postgres_major}")), "must be the literal 'POSTGRES_18'")
}

test_s21_rejects_a_postgres_literal_that_differs_from_platform_yaml if {
	denied_with(with_tofu(tofu_root(reads_platform, "${local.platform.kubernetes_minor}", "POSTGRES_17")), "a_database.main.database_version is 'POSTGRES_17'")
}

test_s21_rejects_a_postgres_literal_when_platform_yaml_moves if {
	files := [
		{"path": "platform.yaml", "contents": {"kubernetes_minor": "1.36", "postgres_major": "19"}},
		{"path": "gcp/envs/prod/main.tf", "contents": tofu_root(reads_platform, "${local.platform.kubernetes_minor}", "POSTGRES_18")},
	]
	denied_with(files, "must be the literal 'POSTGRES_19'")
}

test_s21_rejects_a_variable_for_the_postgres_major if {
	denied_with(with_tofu(tofu_root(reads_platform, "${local.platform.kubernetes_minor}", "${var.database_version}")), "must be the literal 'POSTGRES_18'")
}

test_s21_rejects_a_layer_that_sets_no_kubernetes_minor if {
	root := {"locals": [reads_platform], "resource": {"a_database": {"main": [{"database_version": "POSTGRES_18"}]}}}
	denied_with(with_tofu(root), "no resource of the OpenTofu layer sets min_master_version")
}

test_s21_rejects_a_layer_that_sets_no_postgres_major if {
	root := {"locals": [reads_platform], "resource": {"a_cluster": {"main": [{"min_master_version": "${local.platform.kubernetes_minor}"}]}}}
	denied_with(with_tofu(root), "no resource of the OpenTofu layer sets database_version")
}

# Lot 7: the cluster sits in a module, which reads the minor from a variable
# that the environment root sets from platform.yaml.
module_layer(minor) := [
	{"path": "platform.yaml", "contents": valid_values},
	{"path": "gcp/envs/prod/main.tf", "contents": {
		"locals": [reads_platform],
		"module": {"gke": [{"source": "../../modules/gke", "kubernetes_minor": minor}]},
		"resource": {"a_database": {"main": [{"database_version": "POSTGRES_18"}]}},
	}},
	{"path": "gcp/modules/gke/main.tf", "contents": {"resource": {"a_cluster": {"main": [{"min_master_version": "${var.kubernetes_minor}"}]}}}},
]

test_s21_accepts_a_module_that_reads_the_minor_of_the_root if {
	accepted(module_layer("${local.platform.kubernetes_minor}"))
}

test_s21_rejects_a_module_minor_that_the_root_does_not_read if {
	denied_with(module_layer("1.36"), "a_cluster.main.min_master_version is '${var.kubernetes_minor}'")
}

# The Postgres image of the local layer (T065).
postgres_statefulset(image) := {
	"apiVersion": "apps/v1",
	"kind": "StatefulSet",
	"metadata": {"name": "postgres"},
	"spec": {"template": {"spec": {"containers": [{"name": "postgres", "image": image}]}}},
}

with_postgres(image) := [
	{"path": "platform.yaml", "contents": valid_values},
	{"path": "local/data/statefulset.yaml", "contents": postgres_statefulset(image)},
]

test_s21_accepts_a_postgres_image_on_the_platform_major if {
	accepted(with_postgres(pg18))
}

test_s21_rejects_a_postgres_image_on_another_major if {
	denied_with(with_postgres(pg19), "runs the major 19, platform.yaml says postgres_major 18")
}

test_s21_rejects_a_postgres_image_by_tag if {
	denied_with(with_postgres("postgres:18.7-trixie"), "has no <major>.<minor> tag and digest")
}

test_s21_rejects_a_postgres_image_on_a_major_tag if {
	denied_with(with_postgres(pg18_major_tag), "has no <major>.<minor> tag and digest")
}

test_s21_rejects_a_statefulset_without_postgres_image if {
	denied_with(with_postgres("docker.io/library/busybox:1.37.0"), "names no Postgres image")
}

test_s21_reads_the_postgres_image_under_the_golden_repo_of_celian if {
	files := [
		{"path": "project/platform.yaml", "contents": {"kubernetes_minor": "1.36", "postgres_major": "17"}},
		{"path": "project/local/data/statefulset.yaml", "contents": postgres_statefulset(pg18)},
	]
	denied_with(files, "platform.yaml says postgres_major 17")
}

# The cache of the local layer (ADR-015, condition 16): each image of
# local/data/cache/ on the cache_engine_line of platform.yaml.
test_s21_rejects_a_missing_cache_engine_line if {
	denied_with(combined("platform.yaml", {"kubernetes_minor": "1.36", "postgres_major": "18"}), "has no cache_engine_line key")
}

test_s21_rejects_a_cache_engine_line_with_a_patch_number if {
	denied_with(combined("platform.yaml", object.union(valid_values, {"cache_engine_line": "9.1.4"})), "cache_engine_line in platform.yaml is '9.1.4'")
}

pod_with(path, init_image, image) := {"path": path, "contents": {
	"kind": "Deployment",
	"spec": {"template": {"spec": {
		"initContainers": [{"name": "config", "image": init_image}],
		"containers": [{"name": "cache", "image": image}],
	}}},
}}

with_cache(init_image, image) := [
	{"path": "platform.yaml", "contents": valid_values},
	pod_with("local/data/cache/deployment.yaml", init_image, image),
]

test_s21_accepts_cache_images_on_the_platform_line if {
	accepted(with_cache(cache_image("9.1.4-alpine"), cache_image("9.1.4-alpine")))
}

test_s21_accepts_the_cache_files_under_the_golden_repo_of_celian if {
	accepted([
		{"path": "project/platform.yaml", "contents": valid_values},
		pod_with("project/local/data/cache/probe/job.yaml", cache_image("9.1.5-alpine"), cache_image("9.1.5-alpine")),
	])
}

test_s21_rejects_a_cache_image_on_another_line if {
	denied_with(with_cache(cache_image("9.1.4-alpine"), cache_image("9.2.0-alpine")), "container cache in local/data/cache/deployment.yaml runs the line 9.2, platform.yaml says cache_engine_line 9.1")
}

test_s21_rejects_an_init_image_on_another_line if {
	denied_with(with_cache(cache_image("8.1.4-alpine"), cache_image("9.1.4-alpine")), "container config in local/data/cache/deployment.yaml runs the line 8.1")
}

test_s21_rejects_a_cache_image_without_a_version_tag if {
	denied_with(with_cache(cache_image("9.1.4-alpine"), "docker.io/valkey/valkey:latest"), "has no X.Y.Z-alpine tag to compare with cache_engine_line")
}

test_s21_does_not_take_a_line_prefix_for_the_line if {
	denied_with(with_cache(cache_image("9.1.4-alpine"), cache_image("9.11.0-alpine")), "runs the line 9.11")
}
