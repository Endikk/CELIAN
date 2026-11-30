# Tests of S33 (mail_layer.rego), run by `conftest verify`. The valid objects
# are the render of local/mail; each test breaks one field with a JSON patch
# and expects the message of the condition it carries.
package mail_layer

image := "docker.io/axllent/mailpit:v1.34.0@sha256:23a2ef85bc50853ab3093645d1d64679afd8887e89da5e48a88940c172591a4e"

valid_env := [
	{"name": "MP_WEBROOT", "value": "mail"},
	{"name": "MP_UI_AUTH", "valueFrom": {"secretKeyRef": {"name": "mail-ui-auth", "key": "mp-ui-auth"}}},
	{"name": "MP_MAX_MESSAGES", "value": "50"},
	{"name": "MP_MAX_MESSAGE_SIZE", "value": "1"},
	{"name": "MP_DISABLE_VERSION_CHECK", "value": "true"},
]

valid_deployment := {
	"apiVersion": "apps/v1",
	"kind": "Deployment",
	"metadata": {"name": "mailpit", "namespace": "saas-b2b"},
	"spec": {
		"replicas": 1,
		"selector": {"matchLabels": {"app.kubernetes.io/name": "mailpit", "app.kubernetes.io/component": "server"}},
		"template": {
			"metadata": {"labels": {"app.kubernetes.io/name": "mailpit", "app.kubernetes.io/component": "server"}},
			"spec": {
				"automountServiceAccountToken": false,
				"enableServiceLinks": false,
				"securityContext": {
					"runAsNonRoot": true,
					"runAsUser": 65534,
					"runAsGroup": 65534,
					"fsGroup": 65534,
					"seccompProfile": {"type": "RuntimeDefault"},
				},
				"containers": [{
					"name": "mailpit",
					"image": image,
					"env": valid_env,
					"ports": [{"name": "smtp", "containerPort": 1025}, {"name": "http", "containerPort": 8025}],
					"readinessProbe": {"httpGet": {"path": "/mail/readyz", "port": "http"}},
					"livenessProbe": {"httpGet": {"path": "/mail/livez", "port": "http"}},
					"resources": {"requests": {"memory": "32Mi", "cpu": "10m"}, "limits": {"memory": "96Mi"}},
					"securityContext": {
						"allowPrivilegeEscalation": false,
						"readOnlyRootFilesystem": true,
						"capabilities": {"drop": ["ALL"]},
					},
					"volumeMounts": [{"name": "tmp", "mountPath": "/tmp"}],
				}],
				"volumes": [{"name": "tmp", "emptyDir": {"sizeLimit": "64Mi"}}],
			},
		},
	},
}

valid_service := {
	"apiVersion": "v1",
	"kind": "Service",
	"metadata": {"name": "mailpit", "namespace": "saas-b2b"},
	"spec": {
		"type": "ClusterIP",
		"selector": {"app.kubernetes.io/name": "mailpit", "app.kubernetes.io/component": "server"},
		"ports": [
			{"name": "smtp", "port": 1025, "targetPort": "smtp"},
			{"name": "http", "port": 8025, "targetPort": "http"},
		],
	},
}

valid_policy := {
	"apiVersion": "networking.k8s.io/v1",
	"kind": "NetworkPolicy",
	"metadata": {"name": "mailpit", "namespace": "saas-b2b"},
	"spec": {
		"podSelector": {"matchLabels": {"app.kubernetes.io/name": "mailpit"}},
		"policyTypes": ["Ingress", "Egress"],
		"ingress": [
			{
				"from": [{"podSelector": {"matchExpressions": [{"key": "app.kubernetes.io/name", "operator": "In", "values": ["keycloak", "mail-probe"]}]}}],
				"ports": [{"protocol": "TCP", "port": 1025}],
			},
			{
				"from": [{
					"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "envoy-gateway-system"}},
					"podSelector": {"matchLabels": {"app.kubernetes.io/name": "envoy", "app.kubernetes.io/managed-by": "envoy-gateway"}},
				}],
				"ports": [{"protocol": "TCP", "port": 8025}],
			},
		],
	},
}

valid_route := {
	"apiVersion": "gateway.networking.k8s.io/v1",
	"kind": "HTTPRoute",
	"metadata": {"name": "mail", "namespace": "saas-b2b"},
	"spec": {
		"parentRefs": [{"name": "saas-b2b"}],
		"hostnames": ["localhost"],
		"rules": [{
			"matches": [{"path": {"type": "PathPrefix", "value": "/mail"}}],
			"backendRefs": [{"name": "mailpit", "port": 8025}],
		}],
	},
}

# The four objects, as conftest --combine gives them; a patch replaces one.
render(deployment, service, policy, route) := [
	{"path": "local/mail", "contents": deployment},
	{"path": "local/mail", "contents": service},
	{"path": "local/mail", "contents": policy},
	{"path": "local/mail", "contents": route},
]

patched(obj, ops) := json.patch(obj, ops)

container_path := "/spec/template/spec/containers/0"

deployment_with(ops) := render(patched(valid_deployment, ops), valid_service, valid_policy, valid_route)

# Messages that hold a text, whatever the rest of the message says.
denied_with(files, text) if {
	some msg in deny with input as files
	contains(msg, text)
}

test_valid_layer_is_accepted if {
	count(deny) == 0 with input as render(valid_deployment, valid_service, valid_policy, valid_route)
}

# Counts and kinds.

test_missing_service_is_refused if {
	denied_with([{"path": "x", "contents": valid_deployment}, {"path": "x", "contents": valid_policy}, {"path": "x", "contents": valid_route}], "expected one Service mailpit")
}

test_secret_in_the_layer_is_refused if {
	secret := {"apiVersion": "v1", "kind": "Secret", "metadata": {"name": "mail-ui-auth"}}
	denied_with(array.concat(render(valid_deployment, valid_service, valid_policy, valid_route), [{"path": "x", "contents": secret}]), "has no place in the mail layer")
}

# Condition 1.

test_image_without_digest_is_refused if {
	denied_with(deployment_with([{"op": "replace", "path": sprintf("%s/image", [container_path]), "value": "docker.io/axllent/mailpit:v1.34.0"}]), "condition 1")
}

test_other_image_is_refused if {
	denied_with(deployment_with([{"op": "replace", "path": sprintf("%s/image", [container_path]), "value": "docker.io/maildev/maildev:3.0.0@sha256:23a2ef85bc50853ab3093645d1d64679afd8887e89da5e48a88940c172591a4e"}]), "condition 1")
}

test_init_container_is_refused if {
	denied_with(deployment_with([{"op": "add", "path": "/spec/template/spec/initContainers", "value": [{"name": "i", "image": image}]}]), "init container")
}

# Condition 3.

test_root_pod_is_refused if {
	denied_with(deployment_with([{"op": "replace", "path": "/spec/template/spec/securityContext/runAsNonRoot", "value": false}]), "runAsNonRoot")
}

test_pod_without_numeric_user_is_refused if {
	denied_with(deployment_with([{"op": "remove", "path": "/spec/template/spec/securityContext/runAsUser"}]), "runAsUser to a number")
}

test_user_zero_is_refused if {
	denied_with(deployment_with([{"op": "replace", "path": "/spec/template/spec/securityContext/runAsUser", "value": 0}]), "to 0, root")
}

test_missing_seccomp_is_refused if {
	denied_with(deployment_with([{"op": "remove", "path": "/spec/template/spec/securityContext/seccompProfile"}]), "RuntimeDefault")
}

test_service_account_token_is_refused if {
	denied_with(deployment_with([{"op": "replace", "path": "/spec/template/spec/automountServiceAccountToken", "value": true}]), "automountServiceAccountToken")
}

test_writable_root_is_refused if {
	denied_with(deployment_with([{"op": "replace", "path": sprintf("%s/securityContext/readOnlyRootFilesystem", [container_path]), "value": false}]), "readOnlyRootFilesystem")
}

test_privilege_escalation_is_refused if {
	denied_with(deployment_with([{"op": "replace", "path": sprintf("%s/securityContext/allowPrivilegeEscalation", [container_path]), "value": true}]), "allowPrivilegeEscalation")
}

test_capabilities_kept_are_refused if {
	denied_with(deployment_with([{"op": "replace", "path": sprintf("%s/securityContext/capabilities/drop", [container_path]), "value": ["NET_RAW"]}]), "drop every capability")
}

test_capability_added_is_refused if {
	denied_with(deployment_with([{"op": "add", "path": sprintf("%s/securityContext/capabilities/add", [container_path]), "value": ["NET_ADMIN"]}]), "adds a capability")
}

test_unbounded_volume_is_refused if {
	denied_with(deployment_with([{"op": "remove", "path": "/spec/template/spec/volumes/0/emptyDir/sizeLimit"}]), "no sizeLimit")
}

test_volume_in_memory_is_refused if {
	denied_with(deployment_with([{"op": "add", "path": "/spec/template/spec/volumes/0/emptyDir/medium", "value": "Memory"}]), "not on the disk of the node")
}

test_host_path_volume_is_refused if {
	denied_with(deployment_with([{"op": "replace", "path": "/spec/template/spec/volumes/0", "value": {"name": "tmp", "hostPath": {"path": "/tmp"}}}]), "not an emptyDir")
}

test_database_outgrowing_the_volume_is_refused if {
	denied_with(deployment_with([{"op": "replace", "path": sprintf("%s/env/2/value", [container_path]), "value": "500"}]), "over the 64 Mi")
}

test_missing_message_limit_is_refused if {
	denied_with(deployment_with([{"op": "remove", "path": sprintf("%s/env/3", [container_path])}]), "must set MP_MAX_MESSAGE_SIZE to a number")
}

test_missing_tmp_mount_is_refused if {
	denied_with(deployment_with([{"op": "replace", "path": sprintf("%s/volumeMounts", [container_path]), "value": []}]), "mount one volume at /tmp")
}

# Condition 4.

test_relay_is_refused if {
	denied_with(deployment_with([{"op": "add", "path": sprintf("%s/env/-", [container_path]), "value": {"name": "MP_SMTP_RELAY_ALL", "value": "true"}}]), "no relay, forward, webhook")
}

test_webhook_is_refused if {
	denied_with(deployment_with([{"op": "add", "path": sprintf("%s/env/-", [container_path]), "value": {"name": "MP_WEBHOOK_URL", "value": "http://x.invalid"}}]), "MP_WEBHOOK_URL")
}

test_open_send_api_is_refused if {
	denied_with(deployment_with([{"op": "add", "path": sprintf("%s/env/-", [container_path]), "value": {"name": "MP_SEND_API_AUTH_ACCEPT_ANY", "value": "true"}}]), "MP_SEND_API_AUTH_ACCEPT_ANY")
}

test_internal_http_requests_are_refused if {
	denied_with(deployment_with([{"op": "add", "path": sprintf("%s/env/-", [container_path]), "value": {"name": "MP_ALLOW_INTERNAL_HTTP_REQUESTS", "value": "true"}}]), "MP_ALLOW_INTERNAL_HTTP_REQUESTS is true")
}

test_version_check_left_on_is_refused if {
	denied_with(deployment_with([{"op": "replace", "path": sprintf("%s/env/4/value", [container_path]), "value": "false"}]), "MP_DISABLE_VERSION_CHECK")
}

test_env_from_is_refused if {
	denied_with(deployment_with([{"op": "add", "path": sprintf("%s/envFrom", [container_path]), "value": [{"configMapRef": {"name": "x"}}]}]), "envFrom")
}

test_unlisted_setting_is_refused if {
	denied_with(deployment_with([{"op": "add", "path": sprintf("%s/env/-", [container_path]), "value": {"name": "MP_TAG", "value": "a"}}]), "does not list")
}

test_egress_is_refused if {
	policy := patched(valid_policy, [{"op": "add", "path": "/spec/egress", "value": [{}]}])
	denied_with(render(valid_deployment, valid_service, policy, valid_route), "admits an egress")
}

test_policy_without_egress_type_is_refused if {
	policy := patched(valid_policy, [{"op": "replace", "path": "/spec/policyTypes", "value": ["Ingress"]}])
	denied_with(render(valid_deployment, valid_service, policy, valid_route), "Ingress and Egress")
}

test_open_smtp_ingress_is_refused if {
	policy := patched(valid_policy, [{"op": "replace", "path": "/spec/ingress/0/from", "value": [{"podSelector": {}}]}])
	denied_with(render(valid_deployment, valid_service, policy, valid_route), "and nothing else")
}

test_proxy_without_namespace_is_refused if {
	policy := patched(valid_policy, [{"op": "remove", "path": "/spec/ingress/1/from/0/namespaceSelector"}])
	denied_with(render(valid_deployment, valid_service, policy, valid_route), "and nothing else")
}

test_extra_ingress_port_is_refused if {
	policy := patched(valid_policy, [{"op": "add", "path": "/spec/ingress/0/ports/-", "value": {"protocol": "TCP", "port": 1110}}])
	denied_with(render(valid_deployment, valid_service, policy, valid_route), "and nothing else")
}

# Condition 5.

test_node_port_service_is_refused if {
	service := patched(valid_service, [{"op": "replace", "path": "/spec/type", "value": "NodePort"}])
	denied_with(render(valid_deployment, service, valid_policy, valid_route), "only ClusterIP")
}

test_load_balancer_service_is_refused if {
	service := patched(valid_service, [{"op": "replace", "path": "/spec/type", "value": "LoadBalancer"}])
	denied_with(render(valid_deployment, service, valid_policy, valid_route), "only ClusterIP")
}

test_pop3_port_on_the_service_is_refused if {
	service := patched(valid_service, [{"op": "add", "path": "/spec/ports/-", "value": {"name": "pop3", "port": 1110}}])
	denied_with(render(valid_deployment, service, valid_policy, valid_route), "alone, in that order")
}

test_node_port_on_the_service_is_refused if {
	service := patched(valid_service, [{"op": "add", "path": "/spec/ports/0/nodePort", "value": 30025}])
	denied_with(render(valid_deployment, service, valid_policy, valid_route), "without nodePort")
}

test_pop3_variable_is_refused if {
	denied_with(deployment_with([{"op": "add", "path": sprintf("%s/env/-", [container_path]), "value": {"name": "MP_POP3_AUTH_FILE", "value": "/x"}}]), "MP_POP3_AUTH_FILE")
}

test_pop3_container_port_is_refused if {
	denied_with(deployment_with([{"op": "add", "path": sprintf("%s/ports/-", [container_path]), "value": {"name": "pop3", "containerPort": 1110}}]), "alone, found")
}

# Condition 6.

test_literal_credential_is_refused if {
	denied_with(deployment_with([{"op": "replace", "path": sprintf("%s/env/1", [container_path]), "value": {"name": "MP_UI_AUTH", "value": "a:b"}}]), "value of its own")
}

test_credential_from_another_secret_is_refused if {
	denied_with(deployment_with([{"op": "replace", "path": sprintf("%s/env/1/valueFrom/secretKeyRef/name", [container_path]), "value": "cache-auth"}]), "by secretKeyRef")
}

test_missing_credential_is_refused if {
	denied_with(deployment_with([{"op": "remove", "path": sprintf("%s/env/1", [container_path])}]), "sets no MP_UI_AUTH")
}

test_command_is_refused if {
	denied_with(deployment_with([{"op": "add", "path": sprintf("%s/command", [container_path]), "value": ["/mailpit"]}]), "sets command")
}

test_args_are_refused if {
	denied_with(deployment_with([{"op": "add", "path": sprintf("%s/args", [container_path]), "value": ["--ui-auth-file=/x"]}]), "sets args")
}

test_secret_volume_is_refused if {
	denied_with(deployment_with([{"op": "add", "path": "/spec/template/spec/volumes/-", "value": {"name": "auth", "secret": {"secretName": "mail-ui-auth"}}}]), "Secret volume")
}

# Condition 10.

test_missing_memory_limit_is_refused if {
	denied_with(deployment_with([{"op": "remove", "path": sprintf("%s/resources/limits", [container_path])}]), "resources.limits.memory")
}

test_missing_cpu_request_is_refused if {
	denied_with(deployment_with([{"op": "remove", "path": sprintf("%s/resources/requests/cpu", [container_path])}]), "resources.requests.cpu")
}

test_cpu_limit_is_refused if {
	denied_with(deployment_with([{"op": "add", "path": sprintf("%s/resources/limits/cpu", [container_path]), "value": "100m"}]), "CPU limit")
}

test_limit_under_request_is_refused if {
	denied_with(deployment_with([{"op": "replace", "path": sprintf("%s/resources/limits/memory", [container_path]), "value": "16Mi"}]), "under its request")
}

# Condition 14.

test_webroot_other_than_mail_is_refused if {
	denied_with(deployment_with([{"op": "replace", "path": sprintf("%s/env/0/value", [container_path]), "value": "/"}]), "MP_WEBROOT")
}

test_probe_outside_the_prefix_is_refused if {
	denied_with(deployment_with([{"op": "replace", "path": sprintf("%s/readinessProbe/httpGet/path", [container_path]), "value": "/readyz"}]), "follow MP_WEBROOT")
}

test_route_with_other_prefix_is_refused if {
	route := patched(valid_route, [{"op": "replace", "path": "/spec/rules/0/matches/0/path/value", "value": "/"}])
	denied_with(render(valid_deployment, valid_service, valid_policy, route), "PathPrefix /mail")
}

test_route_with_a_filter_is_refused if {
	route := patched(valid_route, [{"op": "add", "path": "/spec/rules/0/filters", "value": [{"type": "URLRewrite"}]}])
	denied_with(render(valid_deployment, valid_service, valid_policy, route), "no filter and no rewrite")
}

test_route_without_host_is_refused if {
	route := patched(valid_route, [{"op": "remove", "path": "/spec/hostnames"}])
	denied_with(render(valid_deployment, valid_service, valid_policy, route), "name localhost")
}

test_route_to_another_gateway_is_refused if {
	route := patched(valid_route, [{"op": "replace", "path": "/spec/parentRefs/0/name", "value": "other"}])
	denied_with(render(valid_deployment, valid_service, valid_policy, route), "one Gateway saas-b2b")
}
