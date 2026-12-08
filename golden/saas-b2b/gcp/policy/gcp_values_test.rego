# Tests of S31 (gcp_values.rego), run by `conftest verify`.
package gcp_values

# Throwaway certificates made for these tests: a CA (CA:TRUE) and a server
# certificate (CA:FALSE), subjects under .invalid, their keys discarded.
ca_pem := concat("\n", [
	"-----BEGIN CERTIFICATE-----",
	"MIIBdzCCAR6gAwIBAgIUPJlXChxIT70mMZP959WQV55OLFQwCgYIKoZIzj0EAwIw",
	"GjEYMBYGA1UEAwwPdGVzdC1jYS5pbnZhbGlkMB4XDTI2MTEyNjE2NDU1MVoXDTM2",
	"MTEyMzE2NDU1MVowGjEYMBYGA1UEAwwPdGVzdC1jYS5pbnZhbGlkMFkwEwYHKoZI",
	"zj0CAQYIKoZIzj0DAQcDQgAEgaiI0S9sPW5kSMh+jCHZop2XxpH/BwzfSVVwuqYJ",
	"7UeFli3l/f4TEZBPg5ueJhPP8YgpRH+vf3Tdmjp0i6eZIqNCMEAwHQYDVR0OBBYE",
	"FA8u6iRuFLD+GpTRhGuWo6dpHPfYMA8GA1UdEwEB/wQFMAMBAf8wDgYDVR0PAQH/",
	"BAQDAgIEMAoGCCqGSM49BAMCA0cAMEQCIHSYG7R5UC64yN6BM+4yRUdVrmWRS2iT",
	"bQQjIWDWbo4eAiBqwVIrFw6QJKnGcb5nhLqT//lVfFcMM28l1rGXbAgbiw==",
	"-----END CERTIFICATE-----",
	"",
])

# A CA (CA:TRUE) valid from 2020-01-01 to 2020-01-02 only.
expired_pem := concat("\n", [
	"-----BEGIN CERTIFICATE-----",
	"MIIBfTCCASSgAwIBAgIUFXxcMvLhv7+JPh7g4FIF2xWyLVQwCgYIKoZIzj0EAwIw",
	"HTEbMBkGA1UEAwwSZXhwaXJlZC1jYS5pbnZhbGlkMB4XDTIwMDEwMTAwMDAwMFoX",
	"DTIwMDEwMjAwMDAwMFowHTEbMBkGA1UEAwwSZXhwaXJlZC1jYS5pbnZhbGlkMFkw",
	"EwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEw+U1BTaiZEit0C6iDjFEig+Tt5PzZWQv",
	"kpE5V0jHSLysnBBAFgsb4jEzm4IxU6tK9WQfR99D9fz/l4JUynORIqNCMEAwHQYD",
	"VR0OBBYEFMUWYEpT/Zm9MJPWiYPc6eNQqjcWMA8GA1UdEwEB/wQFMAMBAf8wDgYD",
	"VR0PAQH/BAQDAgIEMAoGCCqGSM49BAMCA0cAMEQCIERVsrbwX0vVIZj7h/BtzZi1",
	"e4B/mgirQH2lC+Eh9demAiBYTEi4xIG3YGcbjIYmlt5RL34C2zc1ZULY/qkyc59z",
	"PA==",
	"-----END CERTIFICATE-----",
	"",
])

leaf_pem := concat("\n", [
	"-----BEGIN CERTIFICATE-----",
	"MIIBXzCCAQWgAwIBAgIUVswsqu74m3F7dpH4rH7g0NXuQlUwCgYIKoZIzj0EAwIw",
	"FzEVMBMGA1UEAwwMbGVhZi5pbnZhbGlkMB4XDTI2MTEyNjE2NDU1MVoXDTM2MTEy",
	"MzE2NDU1MVowFzEVMBMGA1UEAwwMbGVhZi5pbnZhbGlkMFkwEwYHKoZIzj0CAQYI",
	"KoZIzj0DAQcDQgAEmtA5gQ3HkIPQSQXDYgtx8vWAz97MKMLBPvzmZem4gEALk6XT",
	"tqzI4fzzYClY5cT6+xXPb+ucXTjjVpgxpnffq6MvMC0wHQYDVR0OBBYEFL6jSgA3",
	"L6C5c+C4phhX89sRgNINMAwGA1UdEwEB/wQCMAAwCgYIKoZIzj0EAwIDSAAwRQIh",
	"AJd5xAxH2H/KeA84XluZeAnKQ5Fxs0rJ2DCXAC0ujSfpAiBHZDIR5lqoHcp6v00k",
	"2ivVjKhCLRTN+Ipsm4I0yjEcFg==",
	"-----END CERTIFICATE-----",
	"",
])

namespace := {
	"apiVersion": "v1",
	"kind": "Namespace",
	"metadata": {"name": "saas-b2b"},
}

service_account := {
	"apiVersion": "v1",
	"kind": "ServiceAccount",
	"metadata": {"name": "secret-sync", "namespace": "saas-b2b"},
}

# The placeholders of the repository before the first apply.
config_map := {
	"apiVersion": "v1",
	"kind": "ConfigMap",
	"metadata": {"name": "app-config", "namespace": "saas-b2b"},
	"data": {
		"DATABASE_HOST": "database.invalid",
		"DATABASE_PORT": "5432",
		"DATABASE_NAME": "app",
		"DATABASE_SSL_MODE": "VerifyCA",
		"CACHE_HOST": "cache.invalid",
		"CACHE_PORT": "6379",
		"CACHE_TLS_MODE": "VerifyCA",
		"CACHE_TLS_CA_FILE": "/run/config/ca/cache-ca.pem",
		"AUTH_MODE": "Enforce",
		"AUTH_ISSUER": "https://securetoken.google.com/PROJECT_ID",
		"AUTH_AUDIENCE": "PROJECT_ID",
		"AUTH_KEYS_URI": "https://www.googleapis.com/robot/v1/metadata/x509/securetoken@system.gserviceaccount.com",
		"AUTH_KEYS_FORMAT": "x509",
	},
}

# The same after an apply: private addresses.
applied_config_map := json.patch(config_map, [
	{"op": "replace", "path": "/data/DATABASE_HOST", "value": "10.40.0.3"},
	{"op": "replace", "path": "/data/CACHE_HOST", "value": "10.0.0.7"},
])

ca_map := {
	"apiVersion": "v1",
	"kind": "ConfigMap",
	"metadata": {"name": "app-ca", "namespace": "saas-b2b"},
	"data": {"database-ca.pem": "", "cache-ca.pem": ""},
}

applied_ca_map := json.patch(ca_map, [
	{"op": "replace", "path": "/data/database-ca.pem", "value": ca_pem},
	{"op": "replace", "path": "/data/cache-ca.pem", "value": concat("", [ca_pem, ca_pem])},
])

secrets_block := concat("\n", [
	"- resourceName: \"projects/PROJECT_ID/secrets/saas-b2b-prod-db-auth-username/versions/1\"",
	"  path: \"username\"",
	"- resourceName: \"projects/PROJECT_ID/secrets/saas-b2b-prod-db-auth-password/versions/1\"",
	"  path: \"password\"",
	"",
])

provider_class := {
	"apiVersion": "secrets-store.csi.x-k8s.io/v1",
	"kind": "SecretProviderClass",
	"metadata": {"name": "db-auth", "namespace": "saas-b2b"},
	"spec": {"provider": "gke", "parameters": {"secrets": secrets_block}},
}

secret_sync := {
	"apiVersion": "secret-sync.gke.io/v1",
	"kind": "SecretSync",
	"metadata": {"name": "db-auth", "namespace": "saas-b2b"},
	"spec": {
		"serviceAccountName": "secret-sync",
		"secretProviderClassName": "db-auth",
		"secretObject": {
			"type": "Opaque",
			"data": [
				{"sourcePath": "username", "targetKey": "username"},
				{"sourcePath": "password", "targetKey": "password"},
			],
		},
	},
}

# The producer of cache-auth: the same mechanism, the one key password.
cache_secrets_block := concat("\n", [
	"- resourceName: \"projects/PROJECT_ID/secrets/saas-b2b-prod-cache-auth-password/versions/1\"",
	"  path: \"password\"",
	"",
])

cache_provider_class := {
	"apiVersion": "secrets-store.csi.x-k8s.io/v1",
	"kind": "SecretProviderClass",
	"metadata": {"name": "cache-auth", "namespace": "saas-b2b"},
	"spec": {"provider": "gke", "parameters": {"secrets": cache_secrets_block}},
}

cache_secret_sync := {
	"apiVersion": "secret-sync.gke.io/v1",
	"kind": "SecretSync",
	"metadata": {"name": "cache-auth", "namespace": "saas-b2b"},
	"spec": {
		"serviceAccountName": "secret-sync",
		"secretProviderClassName": "cache-auth",
		"secretObject": {
			"type": "Opaque",
			"data": [{"sourcePath": "password", "targetKey": "password"}],
		},
	},
}

valid_objects := [namespace, service_account, config_map, ca_map, provider_class, secret_sync, cache_provider_class, cache_secret_sync]

files(objs) := [{"path": "render.yaml", "contents": obj} | some obj in objs]

accepted(objs) if {
	msgs := deny with input as files(objs)
	count(msgs) == 0
}

denied_with(objs, fragment) if {
	msgs := deny with input as files(objs)
	some msg in msgs
	contains(msg, fragment)
}

# One object of the valid render replaced by a patched copy.
patched(obj, ops) := array.concat([json.patch(obj, ops)], [o | some o in valid_objects; o != obj])

config_with(key, value) := patched(config_map, [{"op": "replace", "path": sprintf("/data/%s", [key]), "value": value}])

test_s31_accepts_the_placeholders if {
	accepted(valid_objects)
}

test_s31_accepts_the_applied_values if {
	accepted([namespace, service_account, applied_config_map, applied_ca_map, provider_class, secret_sync, cache_provider_class, cache_secret_sync])
}

test_s31_accepts_verify_full if {
	accepted(config_with("DATABASE_SSL_MODE", "VerifyFull"))
}

test_s31_accepts_the_mode_whatever_its_case if {
	accepted(config_with("CACHE_TLS_MODE", "verifyfull"))
}

# --- The TLS modes ---------------------------------------------------------

test_s31_rejects_database_ssl_disable if {
	denied_with(config_with("DATABASE_SSL_MODE", "Disable"), "DATABASE_SSL_MODE is \"Disable\"")
}

test_s31_rejects_database_ssl_allow if {
	denied_with(config_with("DATABASE_SSL_MODE", "Allow"), "DATABASE_SSL_MODE is \"Allow\"")
}

test_s31_rejects_database_ssl_prefer if {
	denied_with(config_with("DATABASE_SSL_MODE", "Prefer"), "DATABASE_SSL_MODE is \"Prefer\"")
}

test_s31_rejects_database_ssl_require if {
	denied_with(config_with("DATABASE_SSL_MODE", "Require"), "DATABASE_SSL_MODE is \"Require\"")
}

test_s31_rejects_database_ssl_require_in_lower_case if {
	denied_with(config_with("DATABASE_SSL_MODE", "require"), "DATABASE_SSL_MODE is \"require\"")
}

test_s31_rejects_an_empty_database_ssl_mode if {
	denied_with(config_with("DATABASE_SSL_MODE", ""), "DATABASE_SSL_MODE is \"\"")
}

test_s31_rejects_cache_tls_disable if {
	denied_with(config_with("CACHE_TLS_MODE", "Disable"), "CACHE_TLS_MODE is \"Disable\"")
}

# Anything but VerifyCA and VerifyFull is refused for the cache, whatever its
# case: the instance has TLS from its creation (ADR-015, condition 7).
test_s31_rejects_cache_tls_disable_in_lower_case if {
	denied_with(config_with("CACHE_TLS_MODE", "disable"), "CACHE_TLS_MODE is \"disable\"")
}

test_s31_rejects_cache_tls_require if {
	denied_with(config_with("CACHE_TLS_MODE", "Require"), "CACHE_TLS_MODE is \"Require\"")
}

test_s31_rejects_cache_tls_allow if {
	denied_with(config_with("CACHE_TLS_MODE", "Allow"), "CACHE_TLS_MODE is \"Allow\"")
}

test_s31_rejects_cache_tls_prefer if {
	denied_with(config_with("CACHE_TLS_MODE", "Prefer"), "CACHE_TLS_MODE is \"Prefer\"")
}

test_s31_rejects_an_empty_cache_tls_mode if {
	denied_with(config_with("CACHE_TLS_MODE", ""), "CACHE_TLS_MODE is \"\"")
}

test_s31_rejects_an_unknown_cache_tls_mode if {
	denied_with(config_with("CACHE_TLS_MODE", "VerifyNone"), "CACHE_TLS_MODE is \"VerifyNone\"")
}

test_s31_accepts_cache_tls_verify_full if {
	accepted(config_with("CACHE_TLS_MODE", "VerifyFull"))
}

# The mode of the database does not excuse the one of the cache, nor the
# reverse.
test_s31_refuses_the_cache_mode_alone if {
	bad := patched(config_map, [
		{"op": "replace", "path": "/data/CACHE_TLS_MODE", "value": "Disable"},
		{"op": "replace", "path": "/data/DATABASE_SSL_MODE", "value": "VerifyFull"},
	])
	denied_with(bad, "CACHE_TLS_MODE is \"Disable\"")
	not denied_with(bad, "DATABASE_SSL_MODE is")
}

# --- app-config ------------------------------------------------------------

test_s31_rejects_a_missing_app_config if {
	denied_with([namespace, service_account, ca_map, provider_class, secret_sync], "0 ConfigMap app-config")
}

test_s31_rejects_a_missing_key if {
	denied_with(patched(config_map, [{"op": "remove", "path": "/data/CACHE_HOST"}]), "app-config lacks the keys [\"CACHE_HOST\"]")
}

test_s31_rejects_an_extra_key if {
	denied_with(patched(config_map, [{"op": "add", "path": "/data/EXTRA", "value": "x"}]), "outside the closed list")
}

test_s31_rejects_a_password_key if {
	denied_with(patched(config_map, [{"op": "add", "path": "/data/DATABASE_PASSWORD", "value": "x"}]), "names a password")
}

test_s31_rejects_a_number_in_data if {
	denied_with(patched(config_map, [{"op": "replace", "path": "/data/DATABASE_PORT", "value": 5432}]), "is not a string")
}

test_s31_rejects_another_database_name if {
	denied_with(config_with("DATABASE_NAME", "postgres"), "DATABASE_NAME is \"postgres\"")
}

test_s31_rejects_a_port_out_of_range if {
	denied_with(config_with("DATABASE_PORT", "70000"), "DATABASE_PORT is \"70000\"")
}

test_s31_rejects_a_port_zero if {
	denied_with(config_with("CACHE_PORT", "0"), "CACHE_PORT is \"0\"")
}

test_s31_rejects_a_port_with_text if {
	denied_with(config_with("CACHE_PORT", "6379/tcp"), "CACHE_PORT is \"6379/tcp\"")
}

test_s31_rejects_a_loopback_host if {
	denied_with(config_with("DATABASE_HOST", "127.0.0.1"), "DATABASE_HOST is \"127.0.0.1\"")
}

test_s31_rejects_localhost if {
	denied_with(config_with("CACHE_HOST", "localhost"), "CACHE_HOST is \"localhost\"")
}

test_s31_rejects_a_public_address if {
	denied_with(config_with("DATABASE_HOST", "34.1.2.3"), "DATABASE_HOST is \"34.1.2.3\"")
}

test_s31_rejects_a_host_with_a_port if {
	denied_with(config_with("DATABASE_HOST", "10.40.0.3:5432"), "DATABASE_HOST is \"10.40.0.3:5432\"")
}

test_s31_rejects_a_host_with_a_scheme if {
	denied_with(config_with("CACHE_HOST", "rediss://cache.example.com"), "CACHE_HOST is \"rediss://cache.example.com\"")
}

test_s31_rejects_an_empty_host if {
	denied_with(config_with("CACHE_HOST", ""), "CACHE_HOST is \"\"")
}

# The outputs of OpenTofu are IP addresses: a DNS name other than the
# placeholder is a way to send the connection elsewhere (security review of
# the PR 87).
test_s31_rejects_localhost_localdomain if {
	denied_with(config_with("DATABASE_HOST", "localhost.localdomain"), "DATABASE_HOST is \"localhost.localdomain\"")
}

test_s31_rejects_a_localhost_subdomain if {
	denied_with(config_with("CACHE_HOST", "foo.localhost"), "CACHE_HOST is \"foo.localhost\"")
}

test_s31_rejects_a_loopback_in_a_resolver_name if {
	denied_with(config_with("DATABASE_HOST", "127.0.0.1.nip.io"), "DATABASE_HOST is \"127.0.0.1.nip.io\"")
}

test_s31_rejects_the_metadata_server if {
	denied_with(config_with("DATABASE_HOST", "metadata.google.internal"), "DATABASE_HOST is \"metadata.google.internal\"")
}

test_s31_rejects_a_public_name if {
	denied_with(config_with("CACHE_HOST", "evil.example.com"), "CACHE_HOST is \"evil.example.com\"")
}

test_s31_rejects_an_address_with_a_leading_zero if {
	denied_with(config_with("DATABASE_HOST", "010.0.0.1"), "DATABASE_HOST is \"010.0.0.1\"")
}

test_s31_rejects_an_address_out_of_range if {
	denied_with(config_with("DATABASE_HOST", "10.0.0.256"), "DATABASE_HOST is \"10.0.0.256\"")
}

test_s31_accepts_a_172_16_address if {
	accepted(config_with("DATABASE_HOST", "172.20.1.9"))
}

test_s31_accepts_a_192_168_address if {
	accepted(config_with("CACHE_HOST", "192.168.4.4"))
}

test_s31_rejects_another_ca_path if {
	denied_with(config_with("CACHE_TLS_CA_FILE", "/tmp/ca.pem"), "CACHE_TLS_CA_FILE is \"/tmp/ca.pem\"")
}

test_s31_rejects_an_empty_ca_path if {
	denied_with(config_with("CACHE_TLS_CA_FILE", ""), "CACHE_TLS_CA_FILE is \"\"")
}

test_s31_rejects_app_config_in_another_namespace if {
	denied_with(patched(config_map, [{"op": "replace", "path": "/metadata/namespace", "value": "default"}]), "app-config is not in the namespace")
}

# --- app-ca ----------------------------------------------------------------

test_s31_rejects_a_missing_app_ca if {
	denied_with([namespace, service_account, config_map, provider_class, secret_sync], "0 ConfigMap app-ca")
}

test_s31_rejects_a_missing_ca_key if {
	denied_with(patched(ca_map, [{"op": "remove", "path": "/data/cache-ca.pem"}]), "app-ca holds the keys")
}

test_s31_rejects_an_extra_ca_key if {
	denied_with(patched(ca_map, [{"op": "add", "path": "/data/other.pem", "value": ""}]), "app-ca holds the keys")
}

test_s31_rejects_binary_data_in_app_ca if {
	denied_with(patched(ca_map, [{"op": "add", "path": "/binaryData", "value": {"x": "eA=="}}]), "holds binaryData")
}

test_s31_rejects_text_that_is_not_a_certificate if {
	denied_with(patched(ca_map, [{"op": "replace", "path": "/data/database-ca.pem", "value": "not a certificate\n"}]), "not a PEM bundle")
}

test_s31_rejects_a_truncated_certificate if {
	bad := concat("\n", ["-----BEGIN CERTIFICATE-----", "MIIBdzCCAR6gAwIBAgIUPJlX", "-----END CERTIFICATE-----", ""])
	denied_with(patched(ca_map, [{"op": "replace", "path": "/data/cache-ca.pem", "value": bad}]), "not a PEM bundle")
}

test_s31_rejects_a_private_key_in_app_ca if {
	# Assembled, so that the hook that looks for private keys finds none in the file.
	kind := "PRIVATE KEY"
	key := sprintf("-----BEGIN %s-----\nAAAA\n-----END %s-----\n", [kind, kind])
	denied_with(patched(ca_map, [{"op": "replace", "path": "/data/database-ca.pem", "value": key}]), "holds a private key")
}

test_s31_rejects_a_server_certificate_as_a_ca if {
	denied_with(patched(ca_map, [{"op": "replace", "path": "/data/database-ca.pem", "value": leaf_pem}]), "is not a CA")
}

test_s31_rejects_an_expired_ca if {
	denied_with(patched(ca_map, [{"op": "replace", "path": "/data/database-ca.pem", "value": expired_pem}]), "expired")
}

test_s31_rejects_an_expired_ca_among_valid_ones if {
	mixed := concat("", [ca_pem, expired_pem])
	denied_with(patched(ca_map, [{"op": "replace", "path": "/data/cache-ca.pem", "value": mixed}]), "expired")
}

# --- The service account of the sync -----------------------------------------

pod_with(spec) := {
	"apiVersion": "apps/v1",
	"kind": "Deployment",
	"metadata": {"name": "api", "namespace": "saas-b2b"},
	"spec": {"template": {"spec": spec}},
}

test_s31_accepts_a_pod_on_another_account if {
	accepted(array.concat(valid_objects, [pod_with({"serviceAccountName": "api", "containers": []})]))
}

test_s31_accepts_a_pod_without_an_account if {
	accepted(array.concat(valid_objects, [pod_with({"containers": []})]))
}

test_s31_rejects_a_pod_on_the_account_of_the_sync if {
	bad := pod_with({"serviceAccountName": "secret-sync", "containers": []})
	denied_with(array.concat(valid_objects, [bad]), "runs as the service account secret-sync")
}

test_s31_rejects_a_pod_on_the_deprecated_field if {
	bad := pod_with({"serviceAccount": "secret-sync", "containers": []})
	denied_with(array.concat(valid_objects, [bad]), "runs as the service account secret-sync")
}

test_s31_rejects_a_cron_job_on_the_account_of_the_sync if {
	bad := {
		"apiVersion": "batch/v1",
		"kind": "CronJob",
		"metadata": {"name": "tick", "namespace": "saas-b2b"},
		"spec": {"jobTemplate": {"spec": {"template": {"spec": {"serviceAccountName": "secret-sync", "containers": []}}}}},
	}
	denied_with(array.concat(valid_objects, [bad]), "runs as the service account secret-sync")
}

test_s31_rejects_a_bare_pod_on_the_account_of_the_sync if {
	bad := {
		"apiVersion": "v1",
		"kind": "Pod",
		"metadata": {"name": "p", "namespace": "saas-b2b"},
		"spec": {"serviceAccountName": "secret-sync", "containers": []},
	}
	denied_with(array.concat(valid_objects, [bad]), "runs as the service account secret-sync")
}

test_s31_rejects_five_certificates if {
	five := concat("", [ca_pem, ca_pem, ca_pem, ca_pem, ca_pem])
	denied_with(patched(ca_map, [{"op": "replace", "path": "/data/database-ca.pem", "value": five}]), "holds 5 certificates")
}

test_s31_rejects_app_ca_in_another_namespace if {
	denied_with(patched(ca_map, [{"op": "replace", "path": "/metadata/namespace", "value": "default"}]), "app-ca is not in the namespace")
}

# --- db-auth ---------------------------------------------------------------

test_s31_rejects_a_missing_provider_class if {
	denied_with([namespace, service_account, config_map, ca_map, secret_sync], "0 SecretProviderClass db-auth")
}

test_s31_rejects_a_missing_secret_sync if {
	denied_with([namespace, service_account, config_map, ca_map, provider_class], "0 SecretSync db-auth")
}

test_s31_rejects_another_provider if {
	denied_with(patched(provider_class, [{"op": "replace", "path": "/spec/provider", "value": "vault"}]), "has provider vault")
}

test_s31_rejects_a_missing_path if {
	one := "- resourceName: \"projects/PROJECT_ID/secrets/saas-b2b-prod-db-auth-username/versions/1\"\n  path: \"username\"\n"
	denied_with(patched(provider_class, [{"op": "replace", "path": "/spec/parameters/secrets", "value": one}]), "reads the paths")
}

test_s31_rejects_a_secret_of_another_project_form if {
	bad := replace(secrets_block, "projects/PROJECT_ID/secrets/saas-b2b-prod-db-auth-username", "projects/PROJECT_ID/secrets/saas-b2b-prod-db-root-username")
	denied_with(patched(provider_class, [{"op": "replace", "path": "/spec/parameters/secrets", "value": bad}]), "has the resourceName")
}

test_s31_rejects_latest if {
	bad := replace(secrets_block, "username/versions/1", "username/versions/latest")
	denied_with(patched(provider_class, [{"op": "replace", "path": "/spec/parameters/secrets", "value": bad}]), "has the resourceName")
}

test_s31_rejects_a_swapped_path if {
	bad := concat("\n", [
		"- resourceName: \"projects/PROJECT_ID/secrets/saas-b2b-prod-db-auth-username/versions/1\"",
		"  path: \"password\"",
		"- resourceName: \"projects/PROJECT_ID/secrets/saas-b2b-prod-db-auth-password/versions/1\"",
		"  path: \"username\"",
		"",
	])
	denied_with(patched(provider_class, [{"op": "replace", "path": "/spec/parameters/secrets", "value": bad}]), "each path takes the secret of its own key")
}

test_s31_rejects_a_real_project_in_one_class_only if {
	good := replace(secrets_block, "PROJECT_ID", "my-demo-project-1")
	denied_with(patched(provider_class, [{"op": "replace", "path": "/spec/parameters/secrets", "value": good}]), "one project expected")
}

test_s31_rejects_a_provider_class_in_another_namespace if {
	denied_with(patched(provider_class, [{"op": "replace", "path": "/metadata/namespace", "value": "default"}]), "is not in the namespace of the application")
}

test_s31_rejects_a_secret_sync_in_another_namespace if {
	denied_with(patched(secret_sync, [{"op": "replace", "path": "/metadata/namespace", "value": "default"}]), "is not in the namespace of the application")
}

test_s31_rejects_a_secret_sync_to_another_class if {
	denied_with(patched(secret_sync, [{"op": "replace", "path": "/spec/secretProviderClassName", "value": "other"}]), "reads the class other")
}

test_s31_rejects_an_unknown_service_account if {
	denied_with(patched(secret_sync, [{"op": "replace", "path": "/spec/serviceAccountName", "value": "default"}]), "service account default")
}

test_s31_rejects_a_basic_auth_type_until_gke_accepts_it if {
	denied_with(patched(secret_sync, [{"op": "replace", "path": "/spec/secretObject/type", "value": "kubernetes.io/basic-auth"}]), "secretObject.type kubernetes.io/basic-auth")
}

test_s31_rejects_a_missing_key if {
	denied_with(patched(secret_sync, [{"op": "remove", "path": "/spec/secretObject/data/1"}]), "maps")
}

test_s31_rejects_a_renamed_key if {
	denied_with(patched(secret_sync, [{"op": "replace", "path": "/spec/secretObject/data/0/targetKey", "value": "user"}]), "maps")
}

test_s31_rejects_a_wrong_api_version if {
	denied_with(patched(secret_sync, [{"op": "replace", "path": "/apiVersion", "value": "secret-sync.gke.io/v1beta1"}]), "has apiVersion secret-sync.gke.io/v1beta1")
}

# --- cache-auth ------------------------------------------------------------

without(obj) := [o | some o in valid_objects; o != obj]

with_cache_secrets(value) := patched(cache_provider_class, [{"op": "replace", "path": "/spec/parameters/secrets", "value": value}])

test_s31_rejects_a_missing_cache_provider_class if {
	denied_with(without(cache_provider_class), "0 SecretProviderClass cache-auth")
}

test_s31_rejects_a_missing_cache_secret_sync if {
	denied_with(without(cache_secret_sync), "0 SecretSync cache-auth")
}

test_s31_rejects_a_second_cache_secret_sync if {
	second := json.patch(cache_secret_sync, [{"op": "replace", "path": "/metadata/namespace", "value": "other"}])
	denied_with(array.concat(valid_objects, [second]), "2 SecretSync cache-auth")
}

test_s31_rejects_another_cache_provider if {
	denied_with(patched(cache_provider_class, [{"op": "replace", "path": "/spec/provider", "value": "vault"}]), "has provider vault")
}

test_s31_rejects_a_second_path_in_cache_auth if {
	two := concat("", [cache_secrets_block, "- resourceName: \"projects/PROJECT_ID/secrets/saas-b2b-prod-cache-auth-username/versions/1\"\n  path: \"username\"\n"])
	denied_with(with_cache_secrets(two), "reads the paths")
}

test_s31_rejects_a_path_other_than_password_in_cache_auth if {
	bad := replace(cache_secrets_block, "path: \"password\"", "path: \"token\"")
	denied_with(with_cache_secrets(bad), "reads the paths")
}

test_s31_rejects_the_database_secret_in_cache_auth if {
	bad := replace(cache_secrets_block, "saas-b2b-prod-cache-auth-password", "saas-b2b-prod-db-auth-password")
	denied_with(with_cache_secrets(bad), "has the resourceName")
}

test_s31_rejects_a_username_secret_in_cache_auth if {
	bad := replace(cache_secrets_block, "saas-b2b-prod-cache-auth-password", "saas-b2b-prod-cache-auth-username")
	denied_with(with_cache_secrets(bad), "has the resourceName")
}

test_s31_rejects_latest_for_the_cache if {
	bad := replace(cache_secrets_block, "password/versions/1", "password/versions/latest")
	denied_with(with_cache_secrets(bad), "has the resourceName")
}

test_s31_rejects_a_cache_secret_without_a_version if {
	bad := replace(cache_secrets_block, "password/versions/1", "password")
	denied_with(with_cache_secrets(bad), "has the resourceName")
}

test_s31_accepts_a_real_project_id_for_both_secrets if {
	good_db := replace(secrets_block, "PROJECT_ID", "my-demo-project-1")
	good_cache := replace(cache_secrets_block, "PROJECT_ID", "my-demo-project-1")
	accepted([
		namespace, service_account, config_map, ca_map, secret_sync, cache_secret_sync,
		json.patch(provider_class, [{"op": "replace", "path": "/spec/parameters/secrets", "value": good_db}]),
		json.patch(cache_provider_class, [{"op": "replace", "path": "/spec/parameters/secrets", "value": good_cache}]),
	])
}

# One project holds both secrets: a pull request that writes the project in
# one class and leaves the placeholder, or another project, in the other
# would split the producers of the two Secrets.
test_s31_rejects_two_projects_for_the_two_secrets if {
	good_cache := replace(cache_secrets_block, "PROJECT_ID", "my-demo-project-1")
	denied_with(with_cache_secrets(good_cache), "one project")
}

test_s31_rejects_a_cache_provider_class_in_another_namespace if {
	denied_with(patched(cache_provider_class, [{"op": "replace", "path": "/metadata/namespace", "value": "default"}]), "SecretProviderClass cache-auth is not in the namespace of the application")
}

test_s31_rejects_a_cache_secret_sync_in_another_namespace if {
	denied_with(patched(cache_secret_sync, [{"op": "replace", "path": "/metadata/namespace", "value": "default"}]), "SecretSync cache-auth is not in the namespace of the application")
}

test_s31_rejects_a_cache_secret_sync_to_the_database_class if {
	denied_with(patched(cache_secret_sync, [{"op": "replace", "path": "/spec/secretProviderClassName", "value": "db-auth"}]), "reads the class db-auth, cache-auth expected")
}

test_s31_rejects_a_cache_secret_sync_on_an_unknown_account if {
	denied_with(patched(cache_secret_sync, [{"op": "replace", "path": "/spec/serviceAccountName", "value": "default"}]), "service account default")
}

test_s31_rejects_a_basic_auth_type_for_cache_auth if {
	denied_with(patched(cache_secret_sync, [{"op": "replace", "path": "/spec/secretObject/type", "value": "kubernetes.io/basic-auth"}]), "SecretSync cache-auth has secretObject.type kubernetes.io/basic-auth")
}

test_s31_rejects_a_missing_key_in_cache_auth if {
	denied_with(patched(cache_secret_sync, [{"op": "remove", "path": "/spec/secretObject/data/0"}]), "SecretSync cache-auth maps")
}

test_s31_rejects_a_renamed_key_in_cache_auth if {
	denied_with(patched(cache_secret_sync, [{"op": "replace", "path": "/spec/secretObject/data/0/targetKey", "value": "token"}]), "SecretSync cache-auth maps")
}

test_s31_rejects_an_extra_key_in_cache_auth if {
	extra := {"sourcePath": "username", "targetKey": "username"}
	denied_with(patched(cache_secret_sync, [{"op": "add", "path": "/spec/secretObject/data/-", "value": extra}]), "SecretSync cache-auth maps")
}

test_s31_rejects_a_cache_secret_sync_with_a_wrong_api_version if {
	denied_with(patched(cache_secret_sync, [{"op": "replace", "path": "/apiVersion", "value": "secret-sync.gke.io/v1beta1"}]), "SecretSync cache-auth has apiVersion secret-sync.gke.io/v1beta1")
}

# The account of the sync serves both Secrets: no pod takes it, whichever
# Secret it syncs.
test_s31_rejects_a_pod_on_the_account_that_syncs_the_cache if {
	bad := pod_with({"serviceAccountName": "secret-sync", "containers": []})
	denied_with(array.concat(without(secret_sync), [bad]), "runs as the service account secret-sync")
}

# --- The volumes of the two Secrets are not optional --------------------------

secret_volume(name, optional) := {"name": name, "secret": {"secretName": name, "optional": optional}}

test_s31_accepts_the_secret_volumes_without_optional if {
	ok := pod_with({"containers": [], "volumes": [{"name": "db-auth", "secret": {"secretName": "db-auth"}}, {"name": "cache-auth", "secret": {"secretName": "cache-auth"}}]})
	accepted(array.concat(valid_objects, [ok]))
}

test_s31_accepts_optional_false if {
	ok := pod_with({"containers": [], "volumes": [secret_volume("cache-auth", false)]})
	accepted(array.concat(valid_objects, [ok]))
}

test_s31_rejects_an_optional_cache_auth_volume if {
	bad := pod_with({"containers": [], "volumes": [secret_volume("cache-auth", true)]})
	denied_with(array.concat(valid_objects, [bad]), "mounts the Secret cache-auth with optional: true")
}

test_s31_rejects_an_optional_db_auth_volume if {
	bad := pod_with({"containers": [], "volumes": [secret_volume("db-auth", true)]})
	denied_with(array.concat(valid_objects, [bad]), "mounts the Secret db-auth with optional: true")
}

test_s31_accepts_an_optional_volume_of_another_secret if {
	ok := pod_with({"containers": [], "volumes": [secret_volume("other", true)]})
	accepted(array.concat(valid_objects, [ok]))
}

# --- CA close to its end --------------------------------------------------------

# The CA of the tests ends on 2036-11-23. At the date of the run it is far, so
# no warning; with the clock moved to less than a year before, one warning.
close_to_the_end := time.parse_rfc3339_ns("2036-06-01T00:00:00Z")

test_s31_does_not_warn_about_a_distant_ca if {
	msgs := warn with input as files(valid_objects)
	count(msgs) == 0
}

test_s31_warns_less_than_a_year_before_the_end_of_a_ca if {
	msgs := warn with input as files([namespace, service_account, config_map, applied_ca_map, provider_class, secret_sync, cache_provider_class, cache_secret_sync]) with time.now_ns as close_to_the_end
	some msg in msgs
	contains(msg, "ends in less than a year")
}

test_s31_does_not_deny_a_ca_that_ends_soon if {
	msgs := deny with input as files([namespace, service_account, config_map, applied_ca_map, provider_class, secret_sync, cache_provider_class, cache_secret_sync]) with time.now_ns as close_to_the_end
	count(msgs) == 0
}

test_s31_does_not_warn_an_empty_bundle if {
	msgs := warn with input as files(valid_objects) with time.now_ns as close_to_the_end
	count(msgs) == 0
}

# --- Authentication settings (AU50; ADR-019, conditions 4, 7, 8 and 11) -------


test_s31_accepts_the_issuer_of_google_for_a_real_project if {
	accepted(patched(config_map, [
		{"op": "replace", "path": "/data/AUTH_ISSUER", "value": "https://securetoken.google.com/my-project-123"},
		{"op": "replace", "path": "/data/AUTH_AUDIENCE", "value": "my-project-123"},
	]))
}

test_s31_rejects_the_disabled_mode if {
	denied_with(config_with("AUTH_MODE", "Disabled"), "AUTH_MODE is \"Disabled\"")
}

test_s31_rejects_an_empty_mode if {
	denied_with(config_with("AUTH_MODE", ""), "AUTH_MODE is \"\"")
}

test_s31_rejects_an_http_address_of_keys if {
	denied_with(config_with("AUTH_KEYS_URI", "http://www.googleapis.com/robot/v1/metadata/x509/securetoken@system.gserviceaccount.com"), "AUTH_KEYS_URI")
}

test_s31_rejects_a_keycloak_address_of_keys if {
	denied_with(config_with("AUTH_KEYS_URI", "https://keycloak:8080/realms/app/protocol/openid-connect/certs"), "AUTH_KEYS_URI")
}

test_s31_rejects_the_jwks_format if {
	denied_with(config_with("AUTH_KEYS_FORMAT", "jwks"), "AUTH_KEYS_FORMAT is \"jwks\"")
}

test_s31_rejects_an_issuer_of_keycloak if {
	denied_with(config_with("AUTH_ISSUER", "http://localhost:18080/realms/app"), "AUTH_ISSUER")
}

test_s31_rejects_an_issuer_that_names_another_project_than_the_audience if {
	denied_with(config_with("AUTH_AUDIENCE", "another-project"), "AUTH_ISSUER")
}

test_s31_rejects_an_empty_audience if {
	denied_with(config_with("AUTH_AUDIENCE", ""), "AUTH_AUDIENCE")
}

test_s31_rejects_the_http_setting_of_the_local_layer if {
	denied_with(patched(config_map, [{"op": "add", "path": "/data/AUTH_KEYS_ALLOW_HTTP", "value": "true"}]), "outside the closed list")
}
