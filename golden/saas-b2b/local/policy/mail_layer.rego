# S35: the mail layer of the local target, as ADR-014 wants it (spec 001,
# step 16; ADR-014, conditions 1, 3 to 6, 10 and 14; ADR-006, condition 2):
# - condition 1: one image, docker.io/axllent/mailpit, by tag and digest;
# - condition 3: the pod runs as a numeric non-root user, seccomp
#   RuntimeDefault, no service account token, every container without
#   privilege escalation, with a read-only root and every capability dropped;
#   its volumes are emptyDirs bounded by sizeLimit, and the database that
#   MP_MAX_MESSAGES and MP_MAX_MESSAGE_SIZE allow stays inside the bound;
# - condition 4: none of the settings that send a mail out of the cluster, or
#   that start POP3; MP_DISABLE_VERSION_CHECK is true; the NetworkPolicy gives
#   the pod no way out, and admits the SMTP from the senders and the HTTP
#   from the proxy of the Gateway alone;
# - condition 5: a Service of type ClusterIP on 1025 and 8025 alone, no
#   nodePort, and no port of POP3 anywhere;
# - condition 6: MP_UI_AUTH comes from the Secret mail-ui-auth by secretKeyRef,
#   and no container sets command or args;
# - condition 10: memory and CPU requested, a memory limit, no CPU limit;
# - condition 14: MP_WEBROOT is mail, the probes and the HTTPRoute follow the
#   prefix /mail.
# The layer holds a Deployment, a Service, a NetworkPolicy and an HTTPRoute,
# and nothing else: a Secret is created by task up, never versioned.
#
# Input: the file given to `conftest test --combine`, one entry per YAML
# document (research RS-18): local/tests/static/s35-mail-layer.sh renders
# local/mail with the Kustomize of kubectl, as the standard composition
# applies it.
package mail_layer

label := "S35 (ADR-014)"

label_c1 := "S35 (ADR-014, condition 1)"

label_c3 := "S35 (ADR-014, condition 3)"

label_c4 := "S35 (ADR-014, condition 4)"

label_c5 := "S35 (ADR-014, condition 5)"

label_c6 := "S35 (ADR-006, condition 2; ADR-014, condition 6)"

label_c10 := "S35 (ADR-014, condition 10)"

label_c14 := "S35 (ADR-014, condition 14)"

app_label := "app.kubernetes.io/name"

secret_name := "mail-ui-auth"

secret_key := "mp-ui-auth"

smtp_port := 1025

http_port := 8025

webroot := "mail"

image_pattern := `^docker\.io/axllent/mailpit:v[0-9]+\.[0-9]+\.[0-9]+@sha256:[a-f0-9]{64}$`

# The variables that send a mail out, call a URL, or start POP3 (condition 4
# and 5). MP_ALLOW_INTERNAL_HTTP_REQUESTS is checked on its own: absent or
# false.
forbidden_env := `^MP_(SMTP_RELAY|SMTP_FORWARD|WEBHOOK|POP3|SEND_API_AUTH_ACCEPT_ANY)`

objects contains obj if {
	some file in input
	obj := file.contents
	is_object(obj)
}

named(kind, name) := {obj | some obj in objects; obj.kind == kind; obj.metadata.name == name}

deployments := named("Deployment", "mailpit")

services := named("Service", "mailpit")

policies := named("NetworkPolicy", "mailpit")

routes := named("HTTPRoute", "mail")

allowed_kinds := {"Deployment", "Service", "NetworkPolicy", "HTTPRoute"}

describe(obj) := sprintf("%v %v", [object.get(obj, "kind", null), object.get(object.get(obj, "metadata", {}), "name", null)])

expected_counts := {
	"Deployment mailpit": deployments,
	"Service mailpit": services,
	"NetworkPolicy mailpit": policies,
	"HTTPRoute mail": routes,
}

deny contains msg if {
	some what, found in expected_counts
	count(found) != 1
	msg := sprintf("%s: expected one %s among the checked files, found %v", [label, what, count(found)])
}

deny contains msg if {
	some obj in objects
	not obj.kind in allowed_kinds
	msg := sprintf("%s: %s has no place in the mail layer; it holds a Deployment, a Service, a NetworkPolicy and an HTTPRoute (a Secret is created by task up, never versioned)", [label, describe(obj)])
}

# The Deployment.

deployment := obj if {
	count(deployments) == 1
	some obj in deployments
}

pod_spec := deployment.spec.template.spec

containers := object.get(pod_spec, "containers", [])

server := container if {
	some container in containers
	container.name == "mailpit"
}

env_of(container) := {item.name: item | some item in object.get(container, "env", [])}

deny contains msg if {
	is_object(deployment)
	count(containers) != 1
	msg := sprintf("%s: the Deployment mailpit runs one container, mailpit, found %v", [label, count(containers)])
}

deny contains msg if {
	is_object(deployment)
	count(object.get(pod_spec, "initContainers", [])) != 0
	msg := sprintf("%s: the Deployment mailpit has an init container; the layer runs one image alone", [label_c1])
}

deny contains msg if {
	is_object(deployment)
	object.get(deployment.spec, "replicas", null) != 1
	msg := sprintf("%s: the Deployment mailpit runs %v replicas; ADR-014 wants one", [label, object.get(deployment.spec, "replicas", null)])
}

deny contains msg if {
	is_object(deployment)
	object.get(deployment.spec.template.metadata.labels, app_label, null) != "mailpit"
	msg := sprintf("%s: the pod of the Deployment mailpit must carry the label %s: mailpit, which the NetworkPolicy selects", [label_c4, app_label])
}

deny contains msg if {
	is_object(deployment)
	some container in containers
	not regex.match(image_pattern, object.get(container, "image", ""))
	msg := sprintf("%s: container %v runs %v; ADR-014 wants docker.io/axllent/mailpit by tag and digest", [label_c1, container.name, object.get(container, "image", null)])
}

deny contains msg if {
	is_object(deployment)
	some key, want in {"automountServiceAccountToken": false, "enableServiceLinks": false}
	object.get(pod_spec, key, null) != want
	msg := sprintf("%s: the Deployment mailpit must set %s to %v", [label_c3, key, want])
}

deny contains msg if {
	is_object(deployment)
	context := object.get(pod_spec, "securityContext", {})
	object.get(context, "runAsNonRoot", null) != true
	msg := sprintf("%s: the Deployment mailpit must set securityContext.runAsNonRoot to true: the image declares no user and would run as root (S7 of BENCH-013)", [label_c3])
}

deny contains msg if {
	is_object(deployment)
	context := object.get(pod_spec, "securityContext", {})
	some key in {"runAsUser", "runAsGroup"}
	value := object.get(context, key, null)
	not is_number(value)
	msg := sprintf("%s: the Deployment mailpit must set securityContext.%s to a number, found %v", [label_c3, key, value])
}

deny contains msg if {
	is_object(deployment)
	context := object.get(pod_spec, "securityContext", {})
	some key in {"runAsUser", "runAsGroup"}
	object.get(context, key, null) == 0
	msg := sprintf("%s: the Deployment mailpit sets securityContext.%s to 0, root", [label_c3, key])
}

deny contains msg if {
	is_object(deployment)
	object.get(object.get(object.get(pod_spec, "securityContext", {}), "seccompProfile", {}), "type", null) != "RuntimeDefault"
	msg := sprintf("%s: the Deployment mailpit must set securityContext.seccompProfile.type to RuntimeDefault", [label_c3])
}

deny contains msg if {
	is_object(deployment)
	some key in {"hostNetwork", "hostPID", "hostIPC"}
	object.get(pod_spec, key, false) != false
	msg := sprintf("%s: the Deployment mailpit must not set %s", [label_c3, key])
}

deny contains msg if {
	is_object(deployment)
	some container in containers
	context := object.get(container, "securityContext", {})
	some key, want in {"allowPrivilegeEscalation": false, "readOnlyRootFilesystem": true}
	object.get(context, key, null) != want
	msg := sprintf("%s: container %v must set securityContext.%s to %v", [label_c3, container.name, key, want])
}

deny contains msg if {
	is_object(deployment)
	some container in containers
	capabilities := object.get(object.get(container, "securityContext", {}), "capabilities", {})
	object.get(capabilities, "drop", []) != ["ALL"]
	msg := sprintf("%s: container %v must drop every capability, drop: [ALL]", [label_c3, container.name])
}

deny contains msg if {
	is_object(deployment)
	some container in containers
	context := object.get(container, "securityContext", {})
	object.get(object.get(context, "capabilities", {}), "add", []) != []
	msg := sprintf("%s: container %v adds a capability", [label_c3, container.name])
}

deny contains msg if {
	is_object(deployment)
	some container in containers
	context := object.get(container, "securityContext", {})
	some key in {"privileged", "runAsUser", "runAsGroup", "runAsNonRoot"}
	object.get(context, key, null) != null
	msg := sprintf("%s: container %v sets securityContext.%s; the pod sets the user, and nothing else may change it", [label_c3, container.name, key])
}

volumes := {volume.name: volume | some volume in object.get(pod_spec, "volumes", [])}

deny contains msg if {
	is_object(deployment)
	some name, volume in volumes
	object.get(volume, "emptyDir", null) == null
	msg := sprintf("%s: volume %v of the Deployment mailpit is not an emptyDir; the mails keep nothing, and the credential reaches the pod by secretKeyRef, not by a mounted volume", [label_c3, name])
}

deny contains msg if {
	is_object(deployment)
	some name, volume in volumes
	object.get(volume, "emptyDir", null) != null
	object.get(volume.emptyDir, "sizeLimit", null) == null
	msg := sprintf("%s: the emptyDir %v has no sizeLimit", [label_c3, name])
}

deny contains msg if {
	is_object(deployment)
	some name, volume in volumes
	object.get(volume, "emptyDir", null) != null
	object.get(volume.emptyDir, "medium", "") != ""
	msg := sprintf("%s: the emptyDir %v is not on the disk of the node; its size would count against the memory limit", [label_c3, name])
}

# The database of Mailpit, temporary, lives in /tmp: the volume mounted there
# bounds what MP_MAX_MESSAGES and MP_MAX_MESSAGE_SIZE let in.
tmp_mounts := [mount | some container in containers; some mount in object.get(container, "volumeMounts", []); mount.mountPath == "/tmp"]

deny contains msg if {
	is_object(server)
	count(tmp_mounts) != 1
	msg := sprintf("%s: the container mailpit must mount one volume at /tmp, where its temporary database lives, found %v", [label_c3, count(tmp_mounts)])
}

mebibytes(quantity) := to_number(trim_suffix(quantity, "Mi")) if regex.match(`^[0-9]+Mi$`, quantity)

# The value of a setting of the container as a number, undefined when it is
# not a plain integer.
numeric_env(env, name) := to_number(value) if {
	value := object.get(object.get(env, name, {}), "value", "")
	regex.match(`^[0-9]+$`, value)
}

deny contains msg if {
	some mount in tmp_mounts
	limit := object.get(object.get(object.get(volumes, mount.name, {}), "emptyDir", {}), "sizeLimit", "")
	not mebibytes(limit)
	msg := sprintf("%s: the sizeLimit of the volume at /tmp is written in Mi, found %v", [label_c3, limit])
}

deny contains msg if {
	some mount in tmp_mounts
	limit := mebibytes(object.get(object.get(object.get(volumes, mount.name, {}), "emptyDir", {}), "sizeLimit", ""))
	env := env_of(server)
	messages := numeric_env(env, "MP_MAX_MESSAGES")
	size := numeric_env(env, "MP_MAX_MESSAGE_SIZE")
	messages * size > limit
	msg := sprintf("%s: MP_MAX_MESSAGES %v times MP_MAX_MESSAGE_SIZE %v MB is %v, over the %v Mi of the volume at /tmp", [label_c3, messages, size, messages * size, limit])
}

deny contains msg if {
	is_object(server)
	env := env_of(server)
	some name in {"MP_MAX_MESSAGES", "MP_MAX_MESSAGE_SIZE"}
	not numeric_env(env, name)
	msg := sprintf("%s: the container mailpit must set %s to a number: the defaults, 500 messages of 50 MB, let the database outgrow the volume", [label_c3, name])
}

# Condition 4: nothing that sends a mail, calls a URL or starts POP3.

deny contains msg if {
	some container in containers
	some item in object.get(container, "env", [])
	regex.match(forbidden_env, item.name)
	msg := sprintf("%s: container %v sets %v; no relay, forward, webhook, POP3 nor open Send API (the mails never leave the cluster)", [label_c4, container.name, item.name])
}

deny contains msg if {
	is_object(server)
	value := object.get(object.get(env_of(server), "MP_ALLOW_INTERNAL_HTTP_REQUESTS", {}), "value", "false")
	value != "false"
	msg := sprintf("%s: MP_ALLOW_INTERNAL_HTTP_REQUESTS is %v; the link check and the screenshot would reach the cluster", [label_c4, value])
}

deny contains msg if {
	is_object(server)
	object.get(object.get(env_of(server), "MP_DISABLE_VERSION_CHECK", {}), "value", null) != "true"
	msg := sprintf("%s: the container mailpit must set MP_DISABLE_VERSION_CHECK to true", [label_c4])
}

deny contains msg if {
	some container in containers
	object.get(container, "envFrom", null) != null
	msg := sprintf("%s: container %v sets envFrom; the settings are listed one by one, so that this check sees each", [label_c4, container.name])
}

deny contains msg if {
	some container in containers
	some item in object.get(container, "env", [])
	startswith(item.name, "MP_")
	not item.name in allowed_env
	msg := sprintf("%s: container %v sets %v, a setting that ADR-014 does not list", [label_c4, container.name, item.name])
}

allowed_env := {
	"MP_WEBROOT",
	"MP_UI_AUTH",
	"MP_MAX_MESSAGES",
	"MP_MAX_MESSAGE_SIZE",
	"MP_DISABLE_VERSION_CHECK",
	"MP_ALLOW_INTERNAL_HTTP_REQUESTS",
}

# Condition 5: the ports of the container.

deny contains msg if {
	is_object(server)
	ports := {p.containerPort | some p in object.get(server, "ports", [])}
	ports != {smtp_port, http_port}
	msg := sprintf("%s: the container mailpit must declare ports %v and %v alone, found %v", [label_c5, smtp_port, http_port, ports])
}

# Condition 6: the credential.

deny contains msg if {
	is_object(server)
	object.get(env_of(server), "MP_UI_AUTH", null) == null
	msg := sprintf("%s: the container mailpit sets no MP_UI_AUTH: v1.34.0 refuses to start without a credential, and the interface would be open", [label_c6])
}

deny contains msg if {
	is_object(server)
	item := env_of(server).MP_UI_AUTH
	item.valueFrom.secretKeyRef != {"name": secret_name, "key": secret_key}
	msg := sprintf("%s: MP_UI_AUTH must come from the Secret %v, key %v, by secretKeyRef, found %v", [label_c6, secret_name, secret_key, item])
}

deny contains msg if {
	is_object(server)
	item := env_of(server).MP_UI_AUTH
	object.get(item, "valueFrom", null) == null
	msg := sprintf("%s: MP_UI_AUTH has a value of its own; it must come from the Secret %v by secretKeyRef", [label_c6, secret_name])
}

deny contains msg if {
	some container in containers
	some key in {"command", "args"}
	object.get(container, key, null) != null
	msg := sprintf("%s: container %v sets %s; Mailpit refuses MP_UI_AUTH as an option, and the layer keeps the entrypoint of the image", [label_c6, container.name, key])
}

deny contains msg if {
	is_object(deployment)
	some name, volume in volumes
	object.get(volume, "secret", null) != null
	msg := sprintf("%s: volume %v is a Secret volume; the credential reaches the pod by secretKeyRef alone", [label_c6, name])
}

# Condition 10: requests and a memory limit, no CPU limit.

deny contains msg if {
	is_object(server)
	some path in [["requests", "memory"], ["requests", "cpu"], ["limits", "memory"]]
	object.get(object.get(server, "resources", {}), path, null) == null
	msg := sprintf("%s: the container mailpit must set resources.%s", [label_c10, concat(".", path)])
}

deny contains msg if {
	is_object(server)
	object.get(object.get(server, "resources", {}), ["limits", "cpu"], null) != null
	msg := sprintf("%s: the container mailpit sets a CPU limit; ADR-014 wants none", [label_c10])
}

deny contains msg if {
	is_object(server)
	request := mebibytes(object.get(object.get(server, "resources", {}), ["requests", "memory"], ""))
	limit := mebibytes(object.get(object.get(server, "resources", {}), ["limits", "memory"], ""))
	limit < request
	msg := sprintf("%s: the memory limit of mailpit, %v Mi, is under its request, %v Mi", [label_c10, limit, request])
}

# Condition 14: the prefix.

deny contains msg if {
	is_object(server)
	object.get(object.get(env_of(server), "MP_WEBROOT", {}), "value", null) != webroot
	msg := sprintf("%s: the container mailpit must set MP_WEBROOT to %v, so that its API stays out of /api of the example", [label_c14, webroot])
}

deny contains msg if {
	is_object(server)
	some probe in ["readinessProbe", "livenessProbe"]
	object.get(object.get(object.get(server, probe, {}), "httpGet", {}), "path", null) == null
	msg := sprintf("%s: the container mailpit must set an httpGet %s on its /readyz or /livez under the prefix", [label_c14, probe])
}

deny contains msg if {
	is_object(server)
	paths := {
		"readinessProbe": "/mail/readyz",
		"livenessProbe": "/mail/livez",
	}
	some probe, want in paths
	got := object.get(object.get(object.get(server, probe, {}), "httpGet", {}), "path", null)
	got != null
	got != want
	msg := sprintf("%s: the %s of mailpit must be %v (the health endpoints follow MP_WEBROOT), found %v", [label_c14, probe, want, got])
}

# The Service.

deny contains msg if {
	some service in services
	object.get(service.spec, "type", "ClusterIP") != "ClusterIP"
	msg := sprintf("%s: the Service mailpit is of type %v; only ClusterIP, never NodePort nor LoadBalancer", [label_c5, service.spec.type])
}

deny contains msg if {
	some service in services
	some key in {"externalIPs", "loadBalancerIP", "externalName"}
	object.get(service.spec, key, null) != null
	msg := sprintf("%s: the Service mailpit sets %s", [label_c5, key])
}

deny contains msg if {
	some service in services
	ports := [{"port": p.port, "nodePort": object.get(p, "nodePort", null)} | some p in object.get(service.spec, "ports", [])]
	ports != [{"port": smtp_port, "nodePort": null}, {"port": http_port, "nodePort": null}]
	msg := sprintf("%s: the Service mailpit must expose ports %v and %v alone, in that order, without nodePort, found %v", [label_c5, smtp_port, http_port, ports])
}

deny contains msg if {
	some service in services
	object.get(service.spec, "selector", {}) != {app_label: "mailpit", "app.kubernetes.io/component": "server"}
	msg := sprintf("%s: the Service mailpit must select %s: mailpit and component: server, so that a test pod with the name alone is not reached", [label_c5, app_label])
}

# The NetworkPolicy.

admitted_senders := [{"podSelector": {"matchExpressions": [{"key": app_label, "operator": "In", "values": ["keycloak", "mail-probe"]}]}}]

admitted_proxy := [{
	"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "envoy-gateway-system"}},
	"podSelector": {"matchLabels": {app_label: "envoy", "app.kubernetes.io/managed-by": "envoy-gateway"}},
}]

expected_ingress := [
	{"from": admitted_senders, "ports": [{"protocol": "TCP", "port": smtp_port}]},
	{"from": admitted_proxy, "ports": [{"protocol": "TCP", "port": http_port}]},
]

deny contains msg if {
	some policy in policies
	object.get(policy.spec, "podSelector", {}) != {"matchLabels": {app_label: "mailpit"}}
	msg := sprintf("%s: the NetworkPolicy mailpit must select the pods of %s: mailpit", [label_c4, app_label])
}

deny contains msg if {
	some policy in policies
	{type | some type in object.get(policy.spec, "policyTypes", [])} != {"Ingress", "Egress"}
	msg := sprintf("%s: the NetworkPolicy mailpit must isolate the pod for Ingress and Egress, found %v", [label_c4, object.get(policy.spec, "policyTypes", null)])
}

deny contains msg if {
	some policy in policies
	object.get(policy.spec, "egress", []) != []
	msg := sprintf("%s: the NetworkPolicy mailpit admits an egress; the pod opens no connection", [label_c4])
}

deny contains msg if {
	some policy in policies
	object.get(policy.spec, "ingress", []) != expected_ingress
	msg := sprintf("%s: the NetworkPolicy mailpit must admit the SMTP (TCP %v) from the pods keycloak and mail-probe, and the HTTP (TCP %v) from the proxy of the Gateway, and nothing else, found %v", [label_c4, smtp_port, http_port, object.get(policy.spec, "ingress", null)])
}

# The HTTPRoute.

deny contains msg if {
	some route in routes
	object.get(route.spec, "parentRefs", []) != [{"name": "saas-b2b"}]
	msg := sprintf("%s: the HTTPRoute mail must attach to the one Gateway saas-b2b, found %v", [label_c14, object.get(route.spec, "parentRefs", null)])
}

deny contains msg if {
	some route in routes
	object.get(route.spec, "hostnames", []) != ["localhost"]
	msg := sprintf("%s: the HTTPRoute mail must name localhost, as the other routes of the local layer do", [label_c14])
}

deny contains msg if {
	some route in routes
	rules := object.get(route.spec, "rules", [])
	rules != [{
		"matches": [{"path": {"type": "PathPrefix", "value": "/mail"}}],
		"backendRefs": [{"name": "mailpit", "port": http_port}],
	}]
	msg := sprintf("%s: the HTTPRoute mail must hold one rule, PathPrefix /mail to the Service mailpit on %v, with no filter and no rewrite, found %v", [label_c14, http_port, rules])
}
