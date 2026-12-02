# Tests of S33 (identity_layer.rego), run by `conftest verify`.
package identity_layer

image := "quay.io/keycloak/keycloak:26.8.2@sha256:7e66a96e4739239070aeaf72e4c5decf0f7f682cfc725b9f7ea2b336eaba38b3"

pg_image := "docker.io/library/postgres:18.7-trixie@sha256:eb63372c1e05c755f55fa30cbd07aecc443676fc6c0fa90b9002d01537841e1a"

container_security := {
	"allowPrivilegeEscalation": false,
	"capabilities": {"drop": ["ALL"]},
}

pod_security := {
	"runAsNonRoot": true,
	"runAsUser": 1000,
	"seccompProfile": {"type": "RuntimeDefault"},
}

secret_env(name, secret, key) := {"name": name, "valueFrom": {"secretKeyRef": {"name": secret, "key": key}}}

valid_statefulset := {
	"apiVersion": "apps/v1",
	"kind": "StatefulSet",
	"metadata": {"name": "keycloak", "namespace": "saas-b2b"},
	"spec": {
		"replicas": 1,
		"serviceName": "keycloak-discovery",
		"selector": {"matchLabels": {"app.kubernetes.io/name": "keycloak"}},
		"template": {
			"metadata": {"labels": {"app.kubernetes.io/name": "keycloak"}},
			"spec": {
				"automountServiceAccountToken": false,
				"securityContext": pod_security,
				"initContainers": [{
					"name": "wait-for-database",
					"image": pg_image,
					"command": ["bash", "-c", "until psql --no-password -c 'SELECT 1'; do sleep 2; done"],
					"env": [
						secret_env("PGUSER", "idp-db", "username"),
						secret_env("PGPASSWORD", "idp-db", "password"),
					],
					"securityContext": container_security,
					"resources": {"requests": {"memory": "32Mi"}, "limits": {"memory": "64Mi"}},
				}],
				"containers": [{
					"name": "keycloak",
					"image": image,
					"args": ["start", "--import-realm"],
					"env": [
						secret_env("KC_BOOTSTRAP_ADMIN_USERNAME", "idp-admin", "username"),
						secret_env("KC_BOOTSTRAP_ADMIN_PASSWORD", "idp-admin", "password"),
						secret_env("KC_DB_USERNAME", "idp-db", "username"),
						secret_env("KC_DB_PASSWORD", "idp-db", "password"),
						{"name": "KC_HOSTNAME", "value": "http://localhost:18080"},
						{"name": "KC_HOSTNAME_BACKCHANNEL_DYNAMIC", "value": "true"},
						{"name": "KC_HTTP_ENABLED", "value": "true"},
						{"name": "KC_HTTP_MAX_QUEUED_REQUESTS", "value": "200"},
						{"name": "KC_DB_URL_DATABASE", "value": "keycloak"},
					],
					"securityContext": container_security,
					"resources": {
						"requests": {"memory": "1000Mi", "cpu": "500m"},
						"limits": {"memory": "1250Mi"},
					},
				}],
			},
		},
	},
}

# The SMTP server of the realm app, as the setup Job sets it: the Service
# mailpit, port 1025, no authentication, no TLS, a sender on a reserved domain.
smtp_json := `{"host":"mailpit","port":"1025","from":"keycloak@saas-b2b.invalid","fromDisplayName":"SaaS B2B local","auth":"false","ssl":"false","starttls":"false"}`

job_script(smtp) := sprintf("kcadm.sh update realms/master -s bruteForceProtected=true\nkcadm.sh update realms/app -s 'smtpServer=%s'", [smtp])

job_command(script) := [{"op": "replace", "path": "/spec/template/spec/containers/0/command", "value": ["bash", "-c", script]}]

valid_job := {
	"apiVersion": "batch/v1",
	"kind": "Job",
	"metadata": {"name": "idp-setup", "namespace": "saas-b2b"},
	"spec": {"template": {
		"metadata": {"labels": {"app.kubernetes.io/name": "idp-setup"}},
		"spec": {
			"automountServiceAccountToken": false,
			"securityContext": pod_security,
			"containers": [{
				"name": "setup",
				"image": image,
				"command": ["bash", "-c", job_script(smtp_json)],
				"env": [secret_env("KC_CLI_PASSWORD", "idp-admin", "password")],
				"securityContext": container_security,
				"resources": {"requests": {"memory": "256Mi"}, "limits": {"memory": "512Mi"}},
			}],
		},
	}},
}

service := {
	"apiVersion": "v1",
	"kind": "Service",
	"metadata": {"name": "keycloak"},
	"spec": {"selector": {"app.kubernetes.io/name": "keycloak"}, "ports": [{"name": "http", "port": 8080, "targetPort": "http"}]},
}

headless := {
	"apiVersion": "v1",
	"kind": "Service",
	"metadata": {"name": "keycloak-discovery"},
	"spec": {"clusterIP": "None", "selector": {"app.kubernetes.io/name": "keycloak"}},
}

keycloak_policy := {
	"apiVersion": "networking.k8s.io/v1",
	"kind": "NetworkPolicy",
	"metadata": {"name": "keycloak"},
	"spec": {
		"podSelector": {"matchLabels": {"app.kubernetes.io/name": "keycloak"}},
		"policyTypes": ["Ingress"],
		"ingress": [
			{
				"from": [{
					"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "envoy-gateway-system"}},
					"podSelector": {"matchLabels": {"gateway.envoyproxy.io/owning-gateway-name": "saas-b2b"}},
				}],
				"ports": [{"protocol": "TCP", "port": 8080}],
			},
			{
				"from": [{"podSelector": {"matchExpressions": [{"key": "app.kubernetes.io/name", "operator": "In", "values": ["api", "idp-setup"]}]}}],
				"ports": [{"protocol": "TCP", "port": 8080}],
			},
		],
	},
}

postgres_policy := {
	"apiVersion": "networking.k8s.io/v1",
	"kind": "NetworkPolicy",
	"metadata": {"name": "postgres-keycloak"},
	"spec": {
		"podSelector": {"matchLabels": {"app.kubernetes.io/name": "postgres"}},
		"policyTypes": ["Ingress"],
		"ingress": [{
			"from": [{"podSelector": {"matchLabels": {"app.kubernetes.io/name": "keycloak"}}}],
			"ports": [{"protocol": "TCP", "port": 5432}],
		}],
	},
}

route := {
	"apiVersion": "gateway.networking.k8s.io/v1",
	"kind": "HTTPRoute",
	"metadata": {"name": "keycloak"},
	"spec": {
		"hostnames": ["localhost"],
		"parentRefs": [{"name": "saas-b2b"}],
		"rules": [{
			"matches": [
				{"path": {"type": "PathPrefix", "value": "/realms"}},
				{"path": {"type": "PathPrefix", "value": "/resources"}},
				{"path": {"type": "PathPrefix", "value": "/admin"}},
			],
			"backendRefs": [{"name": "keycloak", "port": 8080}],
		}],
	},
}

valid_realm := {
	"realm": "app",
	"enabled": true,
	"sslRequired": "external",
	"registrationAllowed": true,
	"bruteForceProtected": true,
	"accessTokenLifespan": 300,
	"ssoSessionIdleTimeout": 1800,
	"ssoSessionMaxLifespan": 28800,
	"revokeRefreshToken": true,
	"refreshTokenMaxReuse": 0,
	"clients": [
		{
			"clientId": "saas-b2b-front",
			"publicClient": true,
			"standardFlowEnabled": true,
			"directAccessGrantsEnabled": false,
			"implicitFlowEnabled": false,
			"serviceAccountsEnabled": false,
			"redirectUris": ["http://localhost:18080/", "https://localhost:18443/"],
			"webOrigins": ["http://localhost:18080", "https://localhost:18443"],
			"attributes": {"pkce.code.challenge.method": "S256", "post.logout.redirect.uris": "http://localhost:18080/##https://localhost:18443/"},
			"protocolMappers": [{
				"name": "api-audience",
				"protocol": "openid-connect",
				"protocolMapper": "oidc-audience-mapper",
				"config": {"included.client.audience": "saas-b2b-api", "access.token.claim": "true", "id.token.claim": "false"},
			}],
		},
		{
			"clientId": "saas-b2b-api",
			"publicClient": true,
			"standardFlowEnabled": false,
			"directAccessGrantsEnabled": false,
			"implicitFlowEnabled": false,
			"serviceAccountsEnabled": false,
		},
	],
}

config_map := {
	"apiVersion": "v1",
	"kind": "ConfigMap",
	"metadata": {"name": "keycloak-realm-7d2h9k", "namespace": "saas-b2b"},
	"data": {"app.json": json.marshal(valid_realm)},
}

valid_objects := [valid_statefulset, valid_job, service, headless, keycloak_policy, postgres_policy, route, config_map]

files(objs) := [{"path": "render.yaml", "contents": o} | some o in objs]

accepted(objs) if {
	msgs := deny with input as files(objs)
	count(msgs) == 0
}

denied_with(objs, fragment) if {
	msgs := deny with input as files(objs)
	some msg in msgs
	contains(msg, fragment)
}

# One object changed by a JSON patch, the others as they are.
with_patch(obj, ops) := array.concat([json.patch(obj, ops)], [o | some o in valid_objects; o != obj])

sts_container := "/spec/template/spec/containers/0"

with_realm(realm) := array.concat([json.patch(config_map, [{"op": "replace", "path": "/data/app.json", "value": json.marshal(realm)}])], [o | some o in valid_objects; o != config_map])

front_path := "/clients/0"

test_s33_accepts_the_valid_layer if {
	accepted(valid_objects)
}

test_s33_rejects_a_missing_statefulset if {
	denied_with([valid_job, service, headless, keycloak_policy, postgres_policy, route, config_map], "expected one StatefulSet keycloak")
}

test_s33_rejects_a_secret_in_the_layer if {
	secret := {"apiVersion": "v1", "kind": "Secret", "metadata": {"name": "idp-admin"}, "stringData": {"password": "x"}}
	denied_with(array.concat(valid_objects, [secret]), "Secret idp-admin has no place in the identity layer")
}

test_s33_rejects_an_image_by_tag_alone if {
	ops := [{"op": "replace", "path": sprintf("%s/image", [sts_container]), "value": "quay.io/keycloak/keycloak:26.8.2"}]
	denied_with(with_patch(valid_statefulset, ops), "not quay.io/keycloak/keycloak by tag and digest")
}

test_s33_rejects_two_images if {
	ops := [{"op": "replace", "path": "/spec/template/spec/containers/0/image", "value": "quay.io/keycloak/keycloak:26.8.1@sha256:7e66a96e4739239070aeaf72e4c5decf0f7f682cfc725b9f7ea2b336eaba38b3"}]
	denied_with(with_patch(valid_job, ops), "different images")
}

test_s33_rejects_an_init_container_with_another_image if {
	ops := [{"op": "replace", "path": "/spec/template/spec/initContainers/0/image", "value": "docker.io/library/busybox:1.37.0"}]
	denied_with(with_patch(valid_statefulset, ops), "not the image of Postgres by tag and digest")
}

test_s33_rejects_an_init_container_that_escalates if {
	ops := [{"op": "replace", "path": "/spec/template/spec/initContainers/0/securityContext/allowPrivilegeEscalation", "value": true}]
	denied_with(with_patch(valid_statefulset, ops), "container wait-for-database allows privilege escalation")
}

test_s33_rejects_a_service_account_token if {
	ops := [{"op": "replace", "path": "/spec/template/spec/automountServiceAccountToken", "value": true}]
	denied_with(with_patch(valid_statefulset, ops), "mounts a service account token")
}

test_s33_rejects_a_root_pod if {
	ops := [{"op": "replace", "path": "/spec/template/spec/securityContext/runAsNonRoot", "value": false}]
	denied_with(with_patch(valid_statefulset, ops), "does not set runAsNonRoot")
}

test_s33_rejects_privilege_escalation if {
	ops := [{"op": "replace", "path": sprintf("%s/securityContext/allowPrivilegeEscalation", [sts_container]), "value": true}]
	denied_with(with_patch(valid_statefulset, ops), "allows privilege escalation")
}

test_s33_rejects_a_service_on_the_management_port if {
	ops := [{"op": "add", "path": "/spec/ports/-", "value": {"name": "management", "port": 9000, "targetPort": 9000}}]
	denied_with(with_patch(service, ops), "lists the port 9000")
}

test_s33_rejects_a_target_on_the_management_port if {
	ops := [{"op": "add", "path": "/spec/ports/-", "value": {"name": "other", "port": 8081, "targetPort": 9000}}]
	denied_with(with_patch(service, ops), "sends traffic to the port 9000")
}

test_s33_rejects_a_hostname_that_is_not_a_url if {
	ops := [{"op": "replace", "path": sprintf("%s/env/4/value", [sts_container]), "value": "localhost"}]
	denied_with(with_patch(valid_statefulset, ops), "KC_HOSTNAME is not the full URL")
}

test_s33_rejects_a_hostname_that_is_not_strict if {
	ops := [{"op": "add", "path": sprintf("%s/env/-", [sts_container]), "value": {"name": "KC_HOSTNAME_STRICT", "value": "false"}}]
	denied_with(with_patch(valid_statefulset, ops), "KC_HOSTNAME_STRICT is false")
}

test_s33_rejects_proxy_headers_from_every_address if {
	ops := [{"op": "add", "path": sprintf("%s/env/-", [sts_container]), "value": {"name": "KC_PROXY_HEADERS", "value": "xforwarded"}}]
	denied_with(with_patch(valid_statefulset, ops), "trusts the headers of every address")
}

test_s33_accepts_proxy_headers_from_a_range if {
	ops := [
		{"op": "add", "path": sprintf("%s/env/-", [sts_container]), "value": {"name": "KC_PROXY_HEADERS", "value": "xforwarded"}},
		{"op": "add", "path": sprintf("%s/env/-", [sts_container]), "value": {"name": "KC_PROXY_TRUSTED_ADDRESSES", "value": "10.244.0.0/16"}},
	]
	accepted(with_patch(valid_statefulset, ops))
}

test_s33_rejects_a_missing_backchannel_setting if {
	ops := [{"op": "remove", "path": sprintf("%s/env/5", [sts_container])}]
	denied_with(with_patch(valid_statefulset, ops), "KC_HOSTNAME_BACKCHANNEL_DYNAMIC is not true")
}

test_s33_rejects_the_port_of_the_management_interface_in_the_policy if {
	ops := [{"op": "add", "path": "/spec/ingress/0/ports/-", "value": {"protocol": "TCP", "port": 9000}}]
	denied_with(with_patch(keycloak_policy, ops), "admits the port 9000")
}

test_s33_rejects_a_rule_without_ports if {
	ops := [{"op": "remove", "path": "/spec/ingress/0/ports"}]
	denied_with(with_patch(keycloak_policy, ops), "admits every port")
}

test_s33_rejects_a_rule_without_sources if {
	ops := [{"op": "remove", "path": "/spec/ingress/0/from"}]
	denied_with(with_patch(keycloak_policy, ops), "admits every source")
}

test_s33_rejects_a_policy_without_the_gateway if {
	ops := [{"op": "remove", "path": "/spec/ingress/0"}]
	denied_with(with_patch(keycloak_policy, ops), "does not admit the proxy of the gateway")
}

test_s33_rejects_a_policy_without_the_api if {
	ops := [{"op": "replace", "path": "/spec/ingress/1/from/0/podSelector/matchExpressions/0/values", "value": ["idp-setup"]}]
	denied_with(with_patch(keycloak_policy, ops), "does not admit the pods of the API")
}

test_s33_rejects_a_missing_postgres_policy if {
	denied_with([valid_statefulset, valid_job, service, headless, keycloak_policy, route, config_map], "expected one NetworkPolicy that admits the pods of Keycloak to Postgres")
}

test_s33_rejects_the_root_path_in_the_route if {
	ops := [{"op": "add", "path": "/spec/rules/0/matches/-", "value": {"path": {"type": "PathPrefix", "value": "/"}}}]
	denied_with(with_patch(route, ops), "sends / to it")
}

test_s33_rejects_the_metrics_path_in_the_route if {
	ops := [{"op": "add", "path": "/spec/rules/0/matches/-", "value": {"path": {"type": "PathPrefix", "value": "/metrics"}}}]
	denied_with(with_patch(route, ops), "sends /metrics to it")
}

test_s33_rejects_the_health_path_in_the_route if {
	ops := [{"op": "add", "path": "/spec/rules/0/matches/-", "value": {"path": {"type": "PathPrefix", "value": "/health"}}}]
	denied_with(with_patch(route, ops), "sends /health to it")
}

test_s33_rejects_a_route_without_a_host if {
	ops := [{"op": "remove", "path": "/spec/hostnames"}]
	denied_with(with_patch(route, ops), "names no host localhost")
}

test_s33_rejects_a_password_as_a_value if {
	ops := [{"op": "replace", "path": sprintf("%s/env/1", [sts_container]), "value": {"name": "KC_BOOTSTRAP_ADMIN_PASSWORD", "value": "x"}}]
	denied_with(with_patch(valid_statefulset, ops), "KC_BOOTSTRAP_ADMIN_PASSWORD is given as a value")
}

test_s33_rejects_a_password_from_the_wrong_secret if {
	ops := [{"op": "replace", "path": sprintf("%s/env/3", [sts_container]), "value": secret_env("KC_DB_PASSWORD", "db-auth", "password")}]
	denied_with(with_patch(valid_statefulset, ops), "KC_DB_PASSWORD does not come from the key password of the Secret idp-db")
}

test_s33_rejects_a_known_value_in_the_environment if {
	ops := [{"op": "add", "path": sprintf("%s/env/-", [sts_container]), "value": {"name": "KEYCLOAK_ADMIN_PASSWORD", "value": "admin"}}]
	denied_with(with_patch(valid_statefulset, ops), "known value admin")
}

test_s33_rejects_two_replicas if {
	ops := [{"op": "replace", "path": "/spec/replicas", "value": 2}]
	denied_with(with_patch(valid_statefulset, ops), "has 2 replicas")
}

test_s33_rejects_an_unbounded_queue if {
	ops := [{"op": "remove", "path": sprintf("%s/env/7", [sts_container])}]
	denied_with(with_patch(valid_statefulset, ops), "KC_HTTP_MAX_QUEUED_REQUESTS is not a positive integer")
}

test_s33_rejects_a_shared_database if {
	ops := [{"op": "replace", "path": sprintf("%s/env/8/value", [sts_container]), "value": "app"}]
	denied_with(with_patch(valid_statefulset, ops), "not the database keycloak of its own")
}

test_s33_rejects_a_missing_memory_limit if {
	ops := [{"op": "remove", "path": sprintf("%s/resources/limits", [sts_container])}]
	denied_with(with_patch(valid_statefulset, ops), "has no memory limit")
}

test_s33_rejects_a_missing_memory_request if {
	ops := [{"op": "remove", "path": sprintf("%s/resources/requests/memory", [sts_container])}]
	denied_with(with_patch(valid_statefulset, ops), "requests no memory")
}

test_s33_rejects_a_realm_without_brute_force_detection if {
	denied_with(with_realm(object.union(valid_realm, {"bruteForceProtected": false})), "does not turn brute-force detection on")
}

test_s33_rejects_a_realm_without_registration if {
	denied_with(with_realm(object.union(valid_realm, {"registrationAllowed": false})), "does not allow registration")
}

test_s33_rejects_a_user_in_the_realm if {
	denied_with(with_realm(object.union(valid_realm, {"users": [{"username": "demo"}]})), "the delivered realm holds no user")
}

test_s33_rejects_a_secret_of_a_client if {
	realm := json.patch(valid_realm, [{"op": "add", "path": "/clients/0/secret", "value": "x"}])
	denied_with(with_realm(realm), "the realm holds a secret at")
}

test_s33_rejects_a_confidential_front_client if {
	realm := json.patch(valid_realm, [{"op": "replace", "path": "/clients/0/publicClient", "value": false}])
	denied_with(with_realm(realm), "publicClient at false, true expected")
}

test_s33_rejects_the_password_flow_on_the_front if {
	realm := json.patch(valid_realm, [{"op": "replace", "path": "/clients/0/directAccessGrantsEnabled", "value": true}])
	denied_with(with_realm(realm), "directAccessGrantsEnabled at true, false expected")
}

test_s33_rejects_the_implicit_flow_on_the_front if {
	realm := json.patch(valid_realm, [{"op": "replace", "path": "/clients/0/implicitFlowEnabled", "value": true}])
	denied_with(with_realm(realm), "implicitFlowEnabled at true, false expected")
}

test_s33_rejects_a_front_without_pkce if {
	realm := json.patch(valid_realm, [{"op": "replace", "path": "/clients/0/attributes", "value": {}}])
	denied_with(with_realm(realm), "does not require PKCE with S256")
}

test_s33_rejects_a_plain_pkce_method if {
	realm := json.patch(valid_realm, [{"op": "replace", "path": "/clients/0/attributes/pkce.code.challenge.method", "value": "plain"}])
	denied_with(with_realm(realm), "does not require PKCE with S256")
}

test_s33_rejects_a_wildcard_redirect_uri if {
	realm := json.patch(valid_realm, [{"op": "add", "path": "/clients/0/redirectUris/-", "value": "http://localhost:18080/*"}])
	denied_with(with_realm(realm), "not an exact address of the gateway on the loopback")
}

test_s33_rejects_a_foreign_redirect_uri if {
	realm := json.patch(valid_realm, [{"op": "add", "path": "/clients/0/redirectUris/-", "value": "https://example.org/"}])
	denied_with(with_realm(realm), "not an exact address of the gateway on the loopback")
}

test_s33_rejects_a_missing_audience_mapper if {
	realm := json.patch(valid_realm, [{"op": "remove", "path": "/clients/0/protocolMappers"}])
	denied_with(with_realm(realm), "has 0 oidc-audience-mapper")
}

test_s33_rejects_a_wrong_audience if {
	realm := json.patch(valid_realm, [{"op": "replace", "path": "/clients/0/protocolMappers/0/config/included.client.audience", "value": "account"}])
	denied_with(with_realm(realm), "adds account, saas-b2b-api expected")
}

test_s33_rejects_an_audience_outside_the_access_token if {
	realm := json.patch(valid_realm, [{"op": "replace", "path": "/clients/0/protocolMappers/0/config/access.token.claim", "value": "false"}])
	denied_with(with_realm(realm), "does not add the audience to the access token")
}

test_s33_rejects_an_api_client_with_a_flow if {
	realm := json.patch(valid_realm, [{"op": "replace", "path": "/clients/1/serviceAccountsEnabled", "value": true}])
	denied_with(with_realm(realm), "is only a name for the audience")
}

test_s33_rejects_a_test_client_in_the_realm if {
	realm := json.patch(valid_realm, [{"op": "add", "path": "/clients/-", "value": {"clientId": "e2e-test"}}])
	denied_with(with_realm(realm), "the clients of tests are created by the tests")
}

test_s33_rejects_a_setup_job_without_brute_force if {
	ops := [{"op": "replace", "path": "/spec/template/spec/containers/0/command", "value": ["bash", "-c", "kcadm.sh update realms/master -s sslRequired=external"]}]
	denied_with(with_patch(valid_job, ops), "does not set bruteForceProtected=true on master")
}

test_s33_rejects_a_password_argument_in_the_setup_job if {
	ops := [{"op": "replace", "path": "/spec/template/spec/containers/0/command", "value": ["bash", "-c", "kcadm.sh config credentials --password x; kcadm.sh update realms/master -s bruteForceProtected=true"]}]
	denied_with(with_patch(valid_job, ops), "gives a password in an argument")
}

test_s33_rejects_a_cli_password_as_a_value if {
	ops := [{"op": "replace", "path": "/spec/template/spec/containers/0/env/0", "value": {"name": "KC_CLI_PASSWORD", "value": "x"}}]
	denied_with(with_patch(valid_job, ops), "KC_CLI_PASSWORD of the setup Job")
}

# --- Durations, rotation and sign-out (AU30; ADR-019, conditions 1 and 3) -----------

test_au30_accepts_the_written_durations_and_rotation if {
	accepted(with_realm(valid_realm))
}

test_au30_rejects_a_realm_without_the_access_token_lifespan if {
	denied_with(with_realm(object.remove(valid_realm, ["accessTokenLifespan"])), "accessTokenLifespan")
}

test_au30_rejects_a_realm_without_the_idle_timeout if {
	denied_with(with_realm(object.remove(valid_realm, ["ssoSessionIdleTimeout"])), "ssoSessionIdleTimeout")
}

test_au30_rejects_a_realm_without_the_session_maximum if {
	denied_with(with_realm(object.remove(valid_realm, ["ssoSessionMaxLifespan"])), "ssoSessionMaxLifespan")
}

test_au30_rejects_a_realm_that_does_not_rotate_refresh_tokens if {
	denied_with(with_realm(object.union(valid_realm, {"revokeRefreshToken": false})), "revokeRefreshToken")
}

test_au30_rejects_a_realm_that_lets_a_refresh_token_be_reused if {
	denied_with(with_realm(object.union(valid_realm, {"refreshTokenMaxReuse": 1})), "refreshTokenMaxReuse")
}

test_au30_rejects_an_access_token_that_lives_over_ten_minutes if {
	denied_with(with_realm(object.union(valid_realm, {"accessTokenLifespan": 3600})), "accessTokenLifespan")
}

test_au30_accepts_a_session_of_exactly_eight_hours if {
	accepted(with_realm(object.union(valid_realm, {"ssoSessionMaxLifespan": 28800})))
}

test_au30_rejects_a_session_that_lives_over_eight_hours if {
	denied_with(with_realm(object.union(valid_realm, {"ssoSessionMaxLifespan": 36000})), "ssoSessionMaxLifespan")
}

test_au30_rejects_a_session_maximum_that_is_not_positive if {
	denied_with(with_realm(object.union(valid_realm, {"ssoSessionMaxLifespan": 0})), "ssoSessionMaxLifespan")
}

test_au30_rejects_a_client_without_the_sign_out_addresses if {
	realm := json.patch(valid_realm, [{"op": "remove", "path": "/clients/0/attributes/post.logout.redirect.uris"}])
	denied_with(with_realm(realm), "post.logout.redirect.uris")
}

test_au30_rejects_a_wildcard_sign_out_address if {
	realm := json.patch(valid_realm, [{"op": "replace", "path": "/clients/0/attributes/post.logout.redirect.uris", "value": "http://localhost:18080/*"}])
	denied_with(with_realm(realm), "post.logout.redirect.uris")
}

test_au30_rejects_an_external_sign_out_address if {
	realm := json.patch(valid_realm, [{"op": "replace", "path": "/clients/0/attributes/post.logout.redirect.uris", "value": "https://example.org/"}])
	denied_with(with_realm(realm), "post.logout.redirect.uris")
}

# The SMTP server of the realm app, set by the setup Job: the realm file holds
# none (the rule on smtpServer in the realm stays), and the Job may only point
# the realm at Mailpit, with no authentication, no TLS and a reserved sender.
smtp_denied_with(smtp, fragment) if {
	denied_with(with_patch(valid_job, job_command(job_script(smtp))), fragment)
}

test_s33_accepts_the_smtp_server_of_mailpit if {
	accepted(with_patch(valid_job, job_command(job_script(smtp_json))))
}

test_s33_rejects_a_setup_job_without_the_smtp_server if {
	denied_with(with_patch(valid_job, job_command("kcadm.sh update realms/master -s bruteForceProtected=true")), "does not set the smtpServer of the realm app")
}

test_s33_rejects_a_setup_job_that_sets_the_smtp_server_of_master if {
	script := "kcadm.sh update realms/master -s bruteForceProtected=true -s 'smtpServer={\"host\":\"mailpit\"}'"
	denied_with(with_patch(valid_job, job_command(script)), "does not set the smtpServer of the realm app")
}

test_s33_rejects_another_smtp_host if {
	smtp_denied_with(replace(smtp_json, `"host":"mailpit"`, `"host":"smtp.example.com"`), "the SMTP host of the realm app is")
}

test_s33_rejects_another_smtp_port if {
	smtp_denied_with(replace(smtp_json, `"port":"1025"`, `"port":"587"`), "the SMTP port of the realm app is")
}

test_s33_rejects_smtp_authentication if {
	smtp_denied_with(replace(smtp_json, `"auth":"false"`, `"auth":"true"`), "SMTP authentication")
}

test_s33_rejects_smtp_without_the_authentication_flag if {
	smtp_denied_with(replace(smtp_json, `"auth":"false",`, ""), "SMTP authentication")
}

test_s33_rejects_smtp_tls if {
	smtp_denied_with(replace(smtp_json, `"ssl":"false"`, `"ssl":"true"`), "SMTP TLS")
}

test_s33_rejects_smtp_starttls if {
	smtp_denied_with(replace(smtp_json, `"starttls":"false"`, `"starttls":"true"`), "SMTP TLS")
}

test_s33_rejects_a_smtp_user if {
	smtp_denied_with(replace(smtp_json, `"auth":"false"`, `"auth":"false","user":"someone"`), "SMTP key user")
}

test_s33_rejects_a_smtp_password if {
	smtp_denied_with(replace(smtp_json, `"auth":"false"`, `"auth":"false","password":"x"`), "SMTP key password")
}

test_s33_rejects_a_smtp_sender_on_a_real_domain if {
	smtp_denied_with(replace(smtp_json, "saas-b2b.invalid", "example.com"), "the SMTP sender of the realm app")
}

test_s33_rejects_a_smtp_sender_without_a_domain if {
	smtp_denied_with(replace(smtp_json, "keycloak@saas-b2b.invalid", "keycloak"), "the SMTP sender of the realm app")
}

test_s33_accepts_a_smtp_sender_on_localhost if {
	accepted(with_patch(valid_job, job_command(job_script(replace(smtp_json, "saas-b2b.invalid", "localhost")))))
}

# Every other way to set the SMTP server, or a second place that mentions it, is
# refused: the one conforming line is the only mention of smtpServer, and the
# only update of the realm app.
app_line := sprintf("kcadm.sh update realms/app -s 'smtpServer=%s'", [smtp_json])

job_denied_with(script, fragment) if {
	denied_with(with_patch(valid_job, job_command(script)), fragment)
}

test_s33_rejects_a_dotted_smtp_host_after_the_conforming_line if {
	script := concat("\n", ["kcadm.sh update realms/master -s bruteForceProtected=true", app_line, "kcadm.sh update realms/app -s smtpServer.host=smtp.evil.example"])
	job_denied_with(script, "outside its one update realms/app line")
}

test_s33_rejects_a_dotted_smtp_host_in_place_of_the_json if {
	script := "kcadm.sh update realms/master -s bruteForceProtected=true\nkcadm.sh update realms/app -s smtpServer.host=smtp.evil.example"
	job_denied_with(script, "outside its one update realms/app line")
}

test_s33_rejects_a_dotted_smtp_host_without_the_conforming_line if {
	script := "kcadm.sh update realms/master -s bruteForceProtected=true\nkcadm.sh update realms/app -s smtpServer.host=smtp.evil.example"
	job_denied_with(script, "does not set the smtpServer of the realm app")
}

test_s33_rejects_a_realm_file_for_the_app if {
	script := concat("\n", ["kcadm.sh update realms/master -s bruteForceProtected=true", app_line, "kcadm.sh update realms/app -f /tmp/realm.json"])
	job_denied_with(script, "expected exactly one update realms/app line")
}

test_s33_rejects_a_file_on_the_conforming_line if {
	script := sprintf("%s -f /tmp/realm.json", [app_line])
	job_denied_with(script, "takes a file or a body")
}

test_s33_rejects_a_body_on_the_conforming_line if {
	script := sprintf("%s -b '{}'", [app_line])
	job_denied_with(script, "takes a file or a body")
}

test_s33_rejects_a_second_update_of_the_app if {
	script := concat("\n", [app_line, "kcadm.sh update realms/app -s sslRequired=none"])
	job_denied_with(script, "expected exactly one update realms/app line")
}

test_s33_rejects_a_variable_in_place_of_the_json if {
	script := "smtp='{\"host\":\"smtp.evil.example\"}'\nkcadm.sh update realms/app -s \"smtpServer=$smtp\""
	job_denied_with(script, "outside its one update realms/app line")
}

test_s33_rejects_a_line_cut_by_a_backslash if {
	script := "kcadm.sh update realms/app \\\n  -s 'smtpServer={\"host\":\"smtp.evil.example\",\"port\":\"25\"}'"
	job_denied_with(script, "outside its one update realms/app line")
}

test_s33_rejects_a_second_mention_on_the_conforming_line if {
	script := sprintf("%s -s smtpServer.host=smtp.evil.example", [app_line])
	job_denied_with(script, "more than once")
}

test_s33_rejects_a_comment_that_hides_a_second_mention if {
	script := concat("\n", [app_line, "# smtpServer"])
	job_denied_with(script, "outside its one update realms/app line")
}

test_s33_rejects_a_smtp_server_in_the_realm if {
	denied_with(with_realm(object.union(valid_realm, {"smtpServer": {"host": "mailpit", "port": "1025"}})), "the realm holds smtpServer")
}
