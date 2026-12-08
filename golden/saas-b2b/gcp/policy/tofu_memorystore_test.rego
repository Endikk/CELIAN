# Tests of S15 for Memorystore (tofu_memorystore.rego), run by
# `conftest verify`. Each case changes one thing in a valid root, written as
# conftest parses HCL.
package tofu_memorystore

instance := {
	"instance_id": "${var.name}-cache",
	"location": "${var.region}",
	"labels": "${local.labels}",
	"mode": "CLUSTER_DISABLED",
	"shard_count": 1,
	"replica_count": 0,
	"node_type": "SHARED_CORE_NANO",
	"engine_version": "VALKEY_9_1",
	"authorization_mode": "TOKEN_AUTH",
	"transit_encryption_mode": "SERVER_AUTHENTICATION",
	"server_ca_mode": "GOOGLE_MANAGED_PER_INSTANCE_CA",
	"deletion_protection_enabled": "${var.deletion_protection}",
	"engine_configs": {"maxmemory-policy": "allkeys-lru"},
	"persistence_config": [{"mode": "DISABLED"}],
	"desired_auto_created_endpoints": [{
		"network": "${google_compute_network.main.id}",
		"project_id": "${var.project_id}",
	}],
}

connection_policy := {
	"service_class": "gcp-memorystore",
	"network": "${google_compute_network.main.id}",
	"psc_config": [{"subnetworks": ["${google_compute_subnetwork.main.id}"], "limit": 2}],
}

cluster := {
	"network": "${google_compute_network.main.id}",
	"subnetwork": "${google_compute_subnetwork.main.id}",
}

# The secret that will receive the token, and the read access to it.
cache_secret := {
	"project": "${var.project_id}",
	"secret_id": "${var.name_prefix}-cache-auth-password",
	"labels": "${local.labels}",
	"replication": [{"user_managed": [{"replicas": [{"location": "${var.region}"}]}]}],
}

cache_accessor := {
	"project": "${var.project_id}",
	"secret_id": "${google_secret_manager_secret.cache_auth.secret_id}",
	"role": "roles/secretmanager.secretAccessor",
	"member": "principal://iam.googleapis.com/projects/1/locations/global/workloadIdentityPools/p.svc.id.goog/subject/ns/saas-b2b/sa/secret-sync",
}

# Where the primary endpoint of an instance without cluster mode is read.
primary := "flatten([for e in google_memorystore_instance.cache.endpoints : [for c in e.connections : c.psc_auto_connection]])"

host_value := sprintf("${one([for c in %s : c.ip_address if c.connection_type == \"CONNECTION_TYPE_PRIMARY\"])}", [primary])

port_value := sprintf("${one([for c in %s : c.port if c.connection_type == \"CONNECTION_TYPE_PRIMARY\"])}", [primary])

ca_value := "${join(\"\\n\", flatten([for ca in google_memorystore_instance.cache.managed_server_ca[0].ca_certs : ca.certificates]))}"

valid := {
	"resource": {
		"google_memorystore_instance": {"cache": [instance]},
		"google_network_connectivity_service_connection_policy": {"cache": [connection_policy]},
		"google_container_cluster": {"main": [cluster]},
		"google_secret_manager_secret": {"cache_auth": [cache_secret]},
		"google_secret_manager_secret_iam_member": {"cache_auth": [cache_accessor]},
	},
	"output": {
		"cache_host": [{"value": host_value}],
		"cache_port": [{"value": port_value}],
		"cache_server_ca_certs": [{"value": ca_value}],
	},
}

files(contents) := [{"path": "gcp/envs/prod/main.tf", "contents": contents}]

# The valid root after the JSON patch operations ops.
patched(ops) := files(json.patch(valid, ops))

set(path, value) := [{"op": "add", "path": path, "value": value}]

drop(path) := [{"op": "remove", "path": path}]

swap(path, value) := [{"op": "replace", "path": path, "value": value}]

accepted(input_files) if {
	msgs := deny with input as input_files
	count(msgs) == 0
}

denied_with(input_files, fragment) if {
	msgs := deny with input as input_files
	some msg in msgs
	contains(msg, fragment)
}

instance_path := "/resource/google_memorystore_instance/cache/0"

policy_path := "/resource/google_network_connectivity_service_connection_policy/cache/0"

test_s15_accepts_a_valid_root if {
	accepted(files(valid))
}

test_s15_ignores_an_input_without_opentofu_file if {
	accepted([{"path": "platform.yaml", "contents": {"kubernetes_minor": "1.36"}}])
}

# The instance: one, written out.

test_s15_rejects_a_root_without_instance if {
	denied_with(files({"variable": {"x": [{}]}}), "no google_memorystore_instance")
}

test_s15_rejects_two_instances if {
	denied_with(patched(set("/resource/google_memorystore_instance/second", [instance])), "2 google_memorystore_instance blocks")
}

test_s15_rejects_an_instance_with_for_each if {
	denied_with(patched(set(concat("/", [instance_path, "for_each"]), "${toset([\"a\", \"b\"])}")), "for_each multiplies the instance")
}

test_s15_rejects_an_instance_with_count if {
	denied_with(patched(set(concat("/", [instance_path, "count"]), 3)), "count multiplies the instance")
}

# Condition 7.

test_s15_rejects_auth_disabled if {
	denied_with(patched(swap(concat("/", [instance_path, "authorization_mode"]), "AUTH_DISABLED")), "authorization_mode is 'AUTH_DISABLED'")
}

test_s15_rejects_iam_auth if {
	denied_with(patched(swap(concat("/", [instance_path, "authorization_mode"]), "IAM_AUTH")), "it must be written TOKEN_AUTH")
}

test_s15_rejects_an_authorization_mode_left_to_its_default if {
	denied_with(patched(drop(concat("/", [instance_path, "authorization_mode"]))), "authorization_mode is not written")
}

test_s15_rejects_an_authorization_mode_from_a_variable if {
	denied_with(patched(swap(concat("/", [instance_path, "authorization_mode"]), "${var.mode}")), "authorization_mode is '${var.mode}'")
}

test_s15_rejects_transit_encryption_disabled if {
	denied_with(patched(swap(concat("/", [instance_path, "transit_encryption_mode"]), "TRANSIT_ENCRYPTION_DISABLED")), "transit_encryption_mode is 'TRANSIT_ENCRYPTION_DISABLED'")
}

test_s15_rejects_a_transit_encryption_left_to_its_default if {
	denied_with(patched(drop(concat("/", [instance_path, "transit_encryption_mode"]))), "transit_encryption_mode is not written")
}

test_s15_rejects_the_shared_regional_ca if {
	denied_with(patched(swap(concat("/", [instance_path, "server_ca_mode"]), "GOOGLE_MANAGED_SHARED_CA")), "server_ca_mode is 'GOOGLE_MANAGED_SHARED_CA'")
}

test_s15_rejects_a_ca_mode_left_to_its_default if {
	denied_with(patched(drop(concat("/", [instance_path, "server_ca_mode"]))), "server_ca_mode is not written")
}

test_s15_rejects_an_acl_rule_with_a_password if {
	acl := {"rules": [{"username": "default", "rule": "on >password123 ~* +@all"}]}
	denied_with(patched(set("/resource/google_memorystore_acl_policy", {"p": [acl]})), "a rule holds '>'")
}

test_s15_rejects_an_acl_rule_with_a_password_in_the_second_rule if {
	acl := {"rules": [{"username": "a", "rule": "on #abc ~* +@all"}, {"username": "b", "rule": "on >x"}]}
	denied_with(patched(set("/resource/google_memorystore_acl_policy", {"p": [acl]})), "a rule holds '>'")
}

test_s15_rejects_an_acl_rule_that_is_not_a_literal if {
	acl := {"rules": [{"username": "default", "rule": "${var.rule}"}]}
	denied_with(patched(set("/resource/google_memorystore_acl_policy", {"p": [acl]})), "a rule is not a literal")
}

test_s15_accepts_an_acl_rule_with_a_hash if {
	acl := {"rules": [{"username": "default", "rule": "on #0123abcd ~* +@all -@admin"}]}
	accepted(patched(set("/resource/google_memorystore_acl_policy", {"p": [acl]})))
}

test_s15_rejects_a_root_without_connection_policy if {
	denied_with(patched(drop("/resource/google_network_connectivity_service_connection_policy")), "no service connection policy for gcp-memorystore")
}

test_s15_rejects_a_policy_for_another_service if {
	denied_with(patched(swap(concat("/", [policy_path, "service_class"]), "google-cloud-sql")), "the layer holds the policy of Memorystore only")
}

test_s15_rejects_a_policy_on_another_subnetwork if {
	denied_with(patched(swap(concat("/", [policy_path, "psc_config/0/subnetworks"]), ["${google_compute_subnetwork.other.id}"])), "not the subnetwork of the cluster")
}

test_s15_rejects_a_policy_on_two_subnetworks if {
	subnetworks := ["${google_compute_subnetwork.main.id}", "${google_compute_subnetwork.other.id}"]
	denied_with(patched(swap(concat("/", [policy_path, "psc_config/0/subnetworks"]), subnetworks)), "holds 2 entries")
}

test_s15_rejects_a_policy_without_subnetwork if {
	denied_with(patched(swap(concat("/", [policy_path, "psc_config/0/subnetworks"]), [])), "holds 0 entries")
}

test_s15_rejects_a_policy_on_another_network if {
	denied_with(patched(swap(concat("/", [policy_path, "network"]), "${google_compute_network.other.id}")), "not the network of the cluster")
}

test_s15_rejects_an_endpoint_on_another_network if {
	path := concat("/", [instance_path, "desired_auto_created_endpoints/0/network"])
	denied_with(patched(swap(path, "${google_compute_network.other.id}")), "desired_auto_created_endpoints.network")
}

test_s15_rejects_a_policy_without_limit if {
	denied_with(patched(drop(concat("/", [policy_path, "psc_config/0/limit"]))), "psc_config.limit is not written")
}

test_s15_rejects_a_policy_with_a_limit_above_two_per_instance if {
	denied_with(patched(swap(concat("/", [policy_path, "psc_config/0/limit"]), 3)), "psc_config.limit is '3'")
}

# Condition 13.

test_s15_rejects_the_cluster_mode if {
	denied_with(patched(swap(concat("/", [instance_path, "mode"]), "CLUSTER")), "mode is 'CLUSTER'")
}

test_s15_rejects_a_mode_left_to_its_default if {
	denied_with(patched(drop(concat("/", [instance_path, "mode"]))), "mode is not written")
}

test_s15_rejects_a_replica if {
	denied_with(patched(swap(concat("/", [instance_path, "replica_count"]), 1)), "replica_count is '1'")
}

test_s15_rejects_replicas_left_to_their_default if {
	denied_with(patched(drop(concat("/", [instance_path, "replica_count"]))), "replica_count is not written")
}

test_s15_rejects_two_shards if {
	denied_with(patched(swap(concat("/", [instance_path, "shard_count"]), 2)), "shard_count is '2'")
}

test_s15_rejects_a_bigger_node_type if {
	denied_with(patched(swap(concat("/", [instance_path, "node_type"]), "STANDARD_SMALL")), "node_type is 'STANDARD_SMALL'")
}

test_s15_rejects_custom_pico_without_a_budget if {
	denied_with(patched(swap(concat("/", [instance_path, "node_type"]), "CUSTOM_PICO")), "node_type is 'CUSTOM_PICO'")
}

test_s15_rejects_a_node_type_from_a_variable if {
	denied_with(patched(swap(concat("/", [instance_path, "node_type"]), "${var.node_type}")), "it must be written SHARED_CORE_NANO")
}

test_s15_rejects_persistence_by_snapshots if {
	denied_with(patched(swap(concat("/", [instance_path, "persistence_config/0/mode"]), "RDB")), "persistence_config.mode is 'RDB'")
}

test_s15_rejects_persistence_left_to_its_default if {
	denied_with(patched(drop(concat("/", [instance_path, "persistence_config"]))), "persistence_config.mode is not written")
}

test_s15_rejects_an_automated_backup if {
	backup := [{"retention": "86400s"}]
	denied_with(patched(set(concat("/", [instance_path, "automated_backup_config"]), backup)), "automated_backup_config is written")
}

test_s15_rejects_a_cross_instance_replication if {
	config := [{"instance_role": "PRIMARY"}]
	denied_with(patched(set(concat("/", [instance_path, "cross_instance_replication_config"]), config)), "cross_instance_replication_config is written")
}

# Condition 15.

test_s15_rejects_the_default_eviction_of_the_service if {
	path := concat("/", [instance_path, "engine_configs/maxmemory-policy"])
	denied_with(patched(swap(path, "volatile-lru")), "engine_configs.maxmemory-policy is 'volatile-lru'")
}

test_s15_rejects_an_eviction_left_to_its_default if {
	denied_with(patched(drop(concat("/", [instance_path, "engine_configs"]))), "engine_configs.maxmemory-policy is not written")
}

test_s15_rejects_engine_configs_that_is_not_a_map if {
	denied_with(patched(swap(concat("/", [instance_path, "engine_configs"]), "${var.configs}")), "engine_configs.maxmemory-policy is not written")
}

# Condition 16.

test_s15_rejects_an_engine_version_left_to_its_default if {
	denied_with(patched(drop(concat("/", [instance_path, "engine_version"]))), "engine_version is not written")
}

test_s15_rejects_an_engine_version_that_is_not_a_line if {
	denied_with(patched(swap(concat("/", [instance_path, "engine_version"]), "9.1")), "engine_version is '9.1'")
}

# Condition 18.

token := "${google_memorystore_auth_token.cache.token}"

test_s15_rejects_an_output_that_carries_the_token if {
	denied_with(patched(set("/output/t", [{"value": token, "sensitive": true}])), "output.t carries the token")
}

test_s15_rejects_an_output_that_wraps_the_token if {
	value := "${nonsensitive(google_memorystore_auth_token.cache.token)}"
	denied_with(patched(set("/output/t", [{"value": value}])), "output.t carries the token")
}

test_s15_accepts_an_output_that_does_not_carry_the_token if {
	accepted(patched(set("/output/ca", [{"value": "${google_memorystore_instance.cache.managed_server_ca}"}])))
}

test_s15_rejects_a_data_source_of_the_token if {
	denied_with(patched(set("/data", {"google_memorystore_auth_token": {"t": [{}]}})), "copies the token into the state")
}

test_s15_rejects_a_local_that_reads_the_token if {
	denied_with(patched(set("/locals", [{"t": token}])), "local.t reads the token")
}

test_s15_accepts_the_token_in_secret_data_wo if {
	version := {"secret_data_wo": token, "secret_data_wo_version": 1}
	accepted(patched(set("/resource/google_secret_manager_secret_version", {"cache": [version]})))
}

test_s15_rejects_the_token_in_another_attribute if {
	version := {"secret_data": token}
	denied_with(patched(set("/resource/google_secret_manager_secret_version", {"cache": [version]})), "secret_data reads the token")
}

test_s15_rejects_the_token_in_another_resource if {
	user := {"password_wo": token, "password_wo_version": 1}
	denied_with(patched(set("/resource/google_sql_user", {"app": [user]})), "password_wo reads the token")
}

test_s15_rejects_the_token_in_a_nested_block if {
	connection := {"settings": [{"labels": token}]}
	denied_with(patched(set("/resource/google_sql_database_instance", {"main": [connection]})), "settings.0.labels reads the token")
}

# Condition 18, every reference to the type, not only `.<name>.token`.

test_s15_rejects_the_whole_token_resource_in_a_local if {
	denied_with(patched(set("/locals", [{"t": "${google_memorystore_auth_token.cache}"}])), "local.t reads the token")
}

test_s15_rejects_values_of_the_token_resource_in_a_local if {
	denied_with(patched(set("/locals", [{"t": "${values(google_memorystore_auth_token.cache)}"}])), "local.t reads the token")
}

test_s15_rejects_an_indexed_token_in_another_attribute if {
	user := {"password_wo": "${google_memorystore_auth_token.cache[\"a\"].token}", "password_wo_version": 1}
	denied_with(patched(set("/resource/google_sql_user", {"app": [user]})), "password_wo reads the token")
}

test_s15_rejects_the_token_resource_in_an_output_through_values if {
	value := "${values(google_memorystore_auth_token.cache)}"
	denied_with(patched(set("/output/t", [{"value": value}])), "output.t carries the token")
}

test_s15_rejects_the_token_resource_in_a_module_argument if {
	denied_with(patched(set("/module", {"m": [{"source": "./m", "t": token}]})), "module.m reads the token")
}

test_s15_accepts_an_indexed_token_in_secret_data_wo if {
	value := "${google_memorystore_auth_token.cache[\"a\"].token}"
	version := {"secret_data_wo": value, "secret_data_wo_version": 1}
	accepted(patched(set("/resource/google_secret_manager_secret_version", {"cache": [version]})))
}

test_s15_accepts_a_dependency_on_the_token_resource if {
	version := {"secret_data_wo": token, "secret_data_wo_version": 1, "depends_on": ["${google_memorystore_auth_token.cache}"]}
	accepted(patched(set("/resource/google_secret_manager_secret_version", {"cache": [version]})))
}

# ACL rule without a token.

test_s15_rejects_nopass_in_any_case if {
	acl := {"rules": [{"username": "default", "rule": "on NoPass ~* +@all"}]}
	denied_with(patched(set("/resource/google_memorystore_acl_policy", {"p": [acl]})), "a rule holds 'nopass'")
}

test_s15_rejects_nopass_in_the_second_rule if {
	acl := {"rules": [{"username": "a", "rule": "on #abc ~* +@all"}, {"username": "b", "rule": "on nopass +@read"}]}
	denied_with(patched(set("/resource/google_memorystore_acl_policy", {"p": [acl]})), "a rule holds 'nopass'")
}

# Resource types that are not part of the layer.

test_s15_rejects_a_user_created_endpoint if {
	extra := {"extra": [{"instance": "x"}]}
	denied_with(patched(set("/resource/google_memorystore_instance_desired_user_created_endpoints", extra)), "google_memorystore_instance_desired_user_created_endpoints.extra: this resource type is not part of the layer")
}

test_s15_rejects_a_redis_cluster if {
	denied_with(patched(set("/resource/google_redis_cluster", {"c": [{"shard_count": 3}]})), "google_redis_cluster.c: this resource type is not part of the layer")
}

# lifecycle and dynamic blocks hide what the instance says.

test_s15_rejects_ignore_changes_on_the_instance if {
	lifecycle := [{"ignore_changes": ["${authorization_mode}"]}]
	denied_with(patched(set(concat("/", [instance_path, "lifecycle"]), lifecycle)), "lifecycle.ignore_changes is written")
}

test_s15_accepts_prevent_destroy_on_the_instance if {
	accepted(patched(set(concat("/", [instance_path, "lifecycle"]), [{"prevent_destroy": true}])))
}

test_s15_rejects_a_dynamic_backup_block if {
	dynamic := {"automated_backup_config": [{"for_each": [1], "content": [{"retention": "86400s"}]}]}
	denied_with(patched(set(concat("/", [instance_path, "dynamic"]), dynamic)), "dynamic \"automated_backup_config\" is written")
}

test_s15_rejects_any_dynamic_block_on_the_instance if {
	dynamic := {"persistence_config": [{"for_each": [1], "content": [{"mode": "AOF"}]}]}
	denied_with(patched(set(concat("/", [instance_path, "dynamic"]), dynamic)), "dynamic \"persistence_config\" is written")
}

# The secret of Secret Manager that the token will fill (condition 18,
# ADR-007 condition 2): declared now, read by the sync of GKE, version written
# once the provider has the token resource.

secret_path := "/resource/google_secret_manager_secret/cache_auth/0"

test_s15_rejects_a_root_without_the_cache_secret if {
	denied_with(patched(drop("/resource/google_secret_manager_secret")), "no google_secret_manager_secret.cache_auth")
}

test_s15_rejects_a_cache_secret_named_after_another_key if {
	denied_with(patched(swap(concat("/", [secret_path, "secret_id"]), "${var.name}-cache-auth-username")), "cache_auth: secret_id is")
}

test_s15_rejects_a_cache_secret_named_after_the_database if {
	denied_with(patched(swap(concat("/", [secret_path, "secret_id"]), "${var.name_prefix}-db-auth-password")), "cache_auth: secret_id is")
}

test_s15_rejects_a_cache_secret_without_an_id if {
	denied_with(patched(drop(concat("/", [secret_path, "secret_id"]))), "cache_auth: secret_id is not written")
}

test_s15_rejects_an_automatic_replication_of_the_cache_secret if {
	denied_with(patched(swap(concat("/", [secret_path, "replication"]), [{"auto": [{}]}])), "one user_managed replica")
}

test_s15_rejects_two_replicas_of_the_cache_secret if {
	two := [{"user_managed": [{"replicas": [{"location": "${var.region}"}, {"location": "europe-west4"}]}]}]
	denied_with(patched(swap(concat("/", [secret_path, "replication"]), two)), "one user_managed replica")
}

test_s15_rejects_a_replica_of_the_cache_secret_in_a_literal_region if {
	other := [{"user_managed": [{"replicas": [{"location": "europe-west4"}]}]}]
	denied_with(patched(swap(concat("/", [secret_path, "replication"]), other)), "one user_managed replica")
}

test_s15_rejects_a_cache_secret_with_for_each if {
	denied_with(patched(set(concat("/", [secret_path, "for_each"]), "${toset([\"a\"])}")), "for_each multiplies the secret")
}

# The existing project path (T166): the secret takes the 0 or 1 count of
# var.existing_secrets, and nothing else; the grant reads the secret created or
# read.
test_s15_accepts_the_count_of_the_existing_secrets_switch if {
	accepted(patched(set(concat("/", [secret_path, "count"]), "${var.existing_secrets ? 0 : 1}")))
}

test_s15_rejects_a_cache_secret_with_another_count if {
	denied_with(patched(set(concat("/", [secret_path, "count"]), 2)), "count multiplies the secret")
}

test_s15_rejects_a_cache_secret_counted_by_another_switch if {
	denied_with(patched(set(concat("/", [secret_path, "count"]), "${var.existing_network == null ? 1 : 0}")), "count multiplies the secret")
}

test_s15_accepts_access_read_through_the_created_or_read_secret if {
	read := "${one(concat([for s in google_secret_manager_secret.cache_auth : s.secret_id], [for s in data.google_secret_manager_secret.cache_auth : s.secret_id]))}"
	accepted(patched(swap("/resource/google_secret_manager_secret_iam_member/cache_auth/0/secret_id", read)))
}

test_s15_rejects_access_to_another_secret if {
	other := swap("/resource/google_secret_manager_secret_iam_member/cache_auth/0/secret_id", "${google_secret_manager_secret.db_auth.secret_id}")
	denied_with(patched(other), "no read access to cache_auth")
}

test_s15_rejects_a_root_without_access_to_the_cache_secret if {
	denied_with(patched(drop("/resource/google_secret_manager_secret_iam_member")), "no read access to cache_auth")
}

test_s15_rejects_access_to_the_cache_secret_with_another_role if {
	other := swap("/resource/google_secret_manager_secret_iam_member/cache_auth/0/role", "roles/secretmanager.admin")
	denied_with(patched(other), "no read access to cache_auth")
}

test_s15_rejects_access_that_names_another_secret if {
	other := swap("/resource/google_secret_manager_secret_iam_member/cache_auth/0/secret_id", "${google_secret_manager_secret.db_auth[\"password\"].secret_id}")
	denied_with(patched(other), "no read access to cache_auth")
}

# What the user copies into gcp/k8s/values/ (gap 87 of main): the primary
# endpoint of an instance without cluster mode, and its CA.

test_s15_rejects_a_root_without_the_cache_host_output if {
	denied_with(patched(drop("/output/cache_host")), "no output cache_host")
}

test_s15_rejects_a_root_without_the_cache_port_output if {
	denied_with(patched(drop("/output/cache_port")), "no output cache_port")
}

test_s15_rejects_a_root_without_the_cache_ca_output if {
	denied_with(patched(drop("/output/cache_server_ca_certs")), "no output cache_server_ca_certs")
}

test_s15_rejects_a_host_that_reads_the_deprecated_discovery_endpoints if {
	bad := swap("/output/cache_host/0/value", "${google_memorystore_instance.cache.discovery_endpoints[0].address}")
	denied_with(patched(bad), "no output cache_host")
}

test_s15_rejects_a_host_that_does_not_pick_the_primary_connection if {
	bad := swap("/output/cache_host/0/value", "${google_memorystore_instance.cache.endpoints[0].connections[0].psc_auto_connection[0].ip_address}")
	denied_with(patched(bad), "output cache_host does not select CONNECTION_TYPE_PRIMARY")
}

test_s15_rejects_a_host_that_picks_the_reader_connection if {
	bad := swap("/output/cache_host/0/value", sprintf("${one([for c in %s : c.ip_address if c.connection_type == \"CONNECTION_TYPE_READER\"])}", [primary]))
	denied_with(patched(bad), "output cache_host does not select CONNECTION_TYPE_PRIMARY")
}

test_s15_rejects_a_port_that_does_not_pick_the_primary_connection if {
	bad := swap("/output/cache_port/0/value", "${google_memorystore_instance.cache.endpoints[0].connections[0].psc_auto_connection[0].port}")
	denied_with(patched(bad), "output cache_port does not select CONNECTION_TYPE_PRIMARY")
}

# The type is compared for equality: the string alone is not enough.

pick(operator) := sprintf("${one([for c in %s : c.ip_address if c.connection_type %s \"CONNECTION_TYPE_PRIMARY\"])}", [primary, operator])

test_s15_rejects_a_host_that_picks_everything_but_the_primary if {
	denied_with(patched(swap("/output/cache_host/0/value", pick("!="))), "output cache_host does not select CONNECTION_TYPE_PRIMARY")
}

test_s15_rejects_a_host_that_only_names_the_primary_type if {
	other := sprintf("${one([for c in %s : c.ip_address if c.connection_type == \"CONNECTION_TYPE_READER\" || \"CONNECTION_TYPE_PRIMARY\" != \"\"])}", [primary])
	denied_with(patched(swap("/output/cache_host/0/value", other)), "output cache_host does not select CONNECTION_TYPE_PRIMARY")
}

test_s15_rejects_a_port_that_picks_everything_but_the_primary if {
	bad := sprintf("${one([for c in %s : c.port if c.connection_type != \"CONNECTION_TYPE_PRIMARY\"])}", [primary])
	denied_with(patched(swap("/output/cache_port/0/value", bad)), "output cache_port does not select CONNECTION_TYPE_PRIMARY")
}

test_s15_rejects_a_host_that_compares_another_attribute if {
	bad := sprintf("${one([for c in %s : c.ip_address if c.network == \"CONNECTION_TYPE_PRIMARY\"])}", [primary])
	denied_with(patched(swap("/output/cache_host/0/value", bad)), "output cache_host does not select CONNECTION_TYPE_PRIMARY")
}

test_s15_accepts_the_equality_with_spaces_around_it if {
	ok := sprintf("${one([for c in %s : c.ip_address if c.connection_type   ==   \"CONNECTION_TYPE_PRIMARY\"])}", [primary])
	accepted(patched(swap("/output/cache_host/0/value", ok)))
}

test_s15_rejects_a_ca_output_that_reads_another_attribute if {
	bad := swap("/output/cache_server_ca_certs/0/value", "${google_memorystore_instance.cache.server_ca_mode}")
	denied_with(patched(bad), "no output cache_server_ca_certs")
}
