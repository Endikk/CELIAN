# S33: the identity layer of the local layer, Keycloak in the standard profile,
# as ADR-013 wants it (spec 001, plan, matrix S33; ADR-013, conditions 1 to 9,
# 11, 14 to 16):
# - condition 1: the image is quay.io/keycloak/keycloak by tag and digest, the
#   same reference in the StatefulSet and in the setup Job;
# - condition 3: the pods pass the restricted profile (non-root, no privilege
#   escalation, every capability dropped, seccomp RuntimeDefault, no service
#   account token); no Service lists the port 9000 of the health checks, by
#   number or by name;
# - condition 4: KC_HOSTNAME is the full URL of the gateway on the loopback,
#   hostname-strict is never turned off, proxy headers are trusted only with
#   KC_PROXY_TRUSTED_ADDRESSES, and a NetworkPolicy admits port 8080 from the
#   proxy of the gateway and the pods of the API alone;
# - condition 5: the HTTPRoute sends Keycloak the paths /realms, /resources and
#   /admin (the console, blueprint decision on question 2) and nothing else, never
#   /metrics nor /health;
# - condition 6: the password of the bootstrap administrator and the
#   credentials of the database come from idp-admin and idp-db by secretKeyRef,
#   never as a value, and the layer holds no known default value;
# - condition 7: the realm of the application turns brute-force detection on,
#   and the setup Job turns it on for master. The setup Job also points the
#   realm app at Mailpit (host mailpit, port 1025, no authentication, no TLS,
#   a sender on a reserved domain): the realm file holds no smtpServer, and
#   the Job holds no credential for it;
# - condition 8: the client of the front is public, asks for PKCE, takes no
#   password flow, no implicit flow, no service account, exact redirect URIs;
#   a mapper puts the audience of the API in the access token; the realm
#   holds no secret, no user, no credential;
# - condition 9: one replica, http-max-queued-requests set, a Postgres
#   NetworkPolicy that admits the pods of Keycloak on 5432;
# - condition 11: requests and a memory limit on the container;
# - conditions 14 and 16: the layer is the one place that names Keycloak, and
#   the settings of the local cluster (HTTP, hostname, import of the realm) live here.
#
# Input: the files given to `conftest test --combine`, one entry per YAML
# document (research RS-18): local/tests/static/s33-identity-layer.sh renders
# local/identity with the Kustomize of kubectl, so that the realm is read from
# its ConfigMap as the cluster gets it, and adds local/identity/setup/job.yaml,
# which task up creates once Keycloak answers.
package identity_layer

label := "S33 (ADR-013)"

label_c1 := "S33 (ADR-013, condition 1)"

label_c3 := "S33 (ADR-013, condition 3)"

label_c4 := "S33 (ADR-013, condition 4)"

label_c5 := "S33 (ADR-013, condition 5)"

label_c6 := "S33 (ADR-007, condition 1; ADR-013, condition 6)"

label_c7 := "S33 (ADR-013, condition 7)"

label_c8 := "S33 (ADR-013, condition 8)"

label_c9 := "S33 (ADR-013, condition 9)"

label_c11 := "S33 (ADR-013, condition 11)"

label_smtp := "S33 (ADR-013, ADR-014: SMTP of the realm app)"

app_label := "app.kubernetes.io/name"

image_pattern := `^quay\.io/keycloak/keycloak:[0-9]+\.[0-9]+\.[0-9]+@sha256:[a-f0-9]{64}$`

init_image_pattern := `^docker\.io/library/postgres:[0-9]+\.[0-9]+-[a-z]+@sha256:[a-f0-9]{64}$`

http_port := 8080

management_port := 9000

hostname_pattern := `^http://localhost:[0-9]{2,5}$`

admin_secret := "idp-admin"

db_secret := "idp-db"

realm_name := "app"

front_client := "saas-b2b-front"

api_client := "saas-b2b-api"

# Values that a default install, a quickstart or a documentation page uses
# (ADR-007, condition 1; ADR-013, condition 6), refused anywhere in the layer.
known_values := {"admin", "keycloak", "change_me", "changeme", "password", "Password1!", "root", "postgres", "mysecretpassword"}

# The paths that the HTTPRoute may send to Keycloak (condition 5 and question 2).
routed_paths := {"/realms", "/resources", "/admin"}

objects contains obj if {
	some file in input
	obj := file.contents
	is_object(obj)
}

named(kind, name) := {obj | some obj in objects; obj.kind == kind; obj.metadata.name == name}

statefulsets := named("StatefulSet", "keycloak")

jobs := named("Job", "idp-setup")

routes := named("HTTPRoute", "keycloak")

services := {obj | some obj in objects; obj.kind == "Service"}

policies := {obj | some obj in objects; obj.kind == "NetworkPolicy"}

config_maps := {obj |
	some obj in objects
	obj.kind == "ConfigMap"
	startswith(obj.metadata.name, "keycloak-realm")
}

allowed_kinds := {"StatefulSet", "Service", "NetworkPolicy", "HTTPRoute", "ConfigMap", "Job"}

describe(obj) := sprintf("%v %v", [object.get(obj, "kind", null), object.get(object.get(obj, "metadata", {}), "name", null)])

workloads := statefulsets | jobs

pod_spec(obj) := obj.spec.template.spec

containers(obj) := {c | some c in pod_spec(obj).containers}

all_containers(obj) := containers(obj) | {c | some c in object.get(pod_spec(obj), "initContainers", [])}

# One of each.
expected_counts := {
	"StatefulSet keycloak": statefulsets,
	"Job idp-setup": jobs,
	"HTTPRoute keycloak": routes,
	"ConfigMap keycloak-realm": config_maps,
}

deny contains msg if {
	some what, found in expected_counts
	count(found) != 1
	msg := sprintf("%s: expected one %s among the checked files, found %v", [label, what, count(found)])
}

deny contains msg if {
	some obj in objects
	not obj.kind in allowed_kinds
	msg := sprintf("%s: %s has no place in the identity layer; it holds a StatefulSet, Services, NetworkPolicies, an HTTPRoute, the ConfigMap of its realm and the setup Job (a Secret is created by task up, never versioned)", [label, describe(obj)])
}

# Condition 1: the image.
deny contains msg if {
	some obj in workloads
	some c in containers(obj)
	not regex.match(image_pattern, c.image)
	msg := sprintf("%s: %s container %s runs %v, not quay.io/keycloak/keycloak by tag and digest", [label_c1, describe(obj), c.name, c.image])
}

deny contains msg if {
	images := {c.image | some obj in workloads; some c in containers(obj)}
	count(images) > 1
	msg := sprintf("%s: the StatefulSet and the setup Job run %v different images: %v; Renovate keeps both in step", [label_c1, count(images), images])
}

# The init container that waits for the database of Keycloak runs the image of
# Postgres, which carries psql and is already on the node: the same reference
# as local/data/statefulset.yaml, by tag and digest (ADR-012, condition 5).
deny contains msg if {
	some obj in workloads
	some c in object.get(pod_spec(obj), "initContainers", [])
	not regex.match(init_image_pattern, c.image)
	msg := sprintf("%s: %s init container %s runs %v, not the image of Postgres by tag and digest", [label_c1, describe(obj), c.name, c.image])
}

# Condition 3: the restricted profile, and no port 9000 in a Service.
deny contains msg if {
	some obj in workloads
	pod := pod_spec(obj)
	object.get(pod, "automountServiceAccountToken", true) != false
	msg := sprintf("%s: %s mounts a service account token", [label_c3, describe(obj)])
}

deny contains msg if {
	some obj in workloads
	pod := pod_spec(obj)
	not object.get(object.get(pod, "securityContext", {}), "runAsNonRoot", false) == true
	msg := sprintf("%s: %s does not set runAsNonRoot", [label_c3, describe(obj)])
}

deny contains msg if {
	some obj in workloads
	pod := pod_spec(obj)
	object.get(object.get(object.get(pod, "securityContext", {}), "seccompProfile", {}), "type", "") != "RuntimeDefault"
	msg := sprintf("%s: %s does not set seccompProfile RuntimeDefault", [label_c3, describe(obj)])
}

deny contains msg if {
	some obj in workloads
	some c in all_containers(obj)
	object.get(object.get(c, "securityContext", {}), "allowPrivilegeEscalation", true) != false
	msg := sprintf("%s: %s container %s allows privilege escalation", [label_c3, describe(obj), c.name])
}

deny contains msg if {
	some obj in workloads
	some c in all_containers(obj)
	drops := object.get(object.get(object.get(c, "securityContext", {}), "capabilities", {}), "drop", [])
	not "ALL" in drops
	msg := sprintf("%s: %s container %s does not drop every capability", [label_c3, describe(obj), c.name])
}

deny contains msg if {
	some svc in services
	some p in svc.spec.ports
	p.port == management_port
	msg := sprintf("%s: %s lists the port %v of the health checks and the metrics", [label_c3, describe(svc), management_port])
}

deny contains msg if {
	some svc in services
	some p in svc.spec.ports
	p.targetPort == management_port
	msg := sprintf("%s: %s sends traffic to the port %v of the health checks and the metrics", [label_c3, describe(svc), management_port])
}

deny contains msg if {
	some svc in services
	some p in svc.spec.ports
	p.targetPort == "management"
	msg := sprintf("%s: %s sends traffic to the management port by name", [label_c3, describe(svc)])
}

# Env of the Keycloak container.
keycloak_env := {e.name: e |
	some sts in statefulsets
	some c in containers(sts)
	c.name == "keycloak"
	some e in c.env
}

deny contains msg if {
	some sts in statefulsets
	count({c | some c in containers(sts); c.name == "keycloak"}) != 1
	msg := sprintf("%s: the StatefulSet keycloak has not exactly one container named keycloak", [label])
}

# Condition 4: hostname, proxy headers, NetworkPolicy.
deny contains msg if {
	count(statefulsets) == 1
	not regex.match(hostname_pattern, object.get(object.get(keycloak_env, "KC_HOSTNAME", {}), "value", ""))
	msg := sprintf("%s: KC_HOSTNAME is not the full URL of the gateway on the loopback (http://localhost:PORT)", [label_c4])
}

deny contains msg if {
	object.get(object.get(keycloak_env, "KC_HOSTNAME_STRICT", {}), "value", "true") == "false"
	msg := sprintf("%s: KC_HOSTNAME_STRICT is false; the hostname would follow the request headers", [label_c4])
}

deny contains msg if {
	"KC_PROXY_HEADERS" in object.keys(keycloak_env)
	not "KC_PROXY_TRUSTED_ADDRESSES" in object.keys(keycloak_env)
	msg := sprintf("%s: KC_PROXY_HEADERS without KC_PROXY_TRUSTED_ADDRESSES trusts the headers of every address", [label_c4])
}

deny contains msg if {
	count(statefulsets) == 1
	object.get(object.get(keycloak_env, "KC_HOSTNAME_BACKCHANNEL_DYNAMIC", {}), "value", "") != "true"
	msg := sprintf("%s: KC_HOSTNAME_BACKCHANNEL_DYNAMIC is not true; the API could not read the keys by the internal address", [label_c4])
}

keycloak_policies := {p |
	some p in policies
	p.spec.podSelector.matchLabels[app_label] == "keycloak"
}

deny contains msg if {
	count(statefulsets) == 1
	count(keycloak_policies) != 1
	msg := sprintf("%s: expected one NetworkPolicy on the pods of Keycloak, found %v", [label_c4, count(keycloak_policies)])
}

deny contains msg if {
	some p in keycloak_policies
	not "Ingress" in p.spec.policyTypes
	msg := sprintf("%s: the NetworkPolicy of Keycloak does not cover Ingress", [label_c4])
}

deny contains msg if {
	some p in keycloak_policies
	some rule in object.get(p.spec, "ingress", [])
	some port in object.get(rule, "ports", [])
	port.port != http_port
	msg := sprintf("%s: the NetworkPolicy of Keycloak admits the port %v; only %v is open", [label_c4, port.port, http_port])
}

deny contains msg if {
	some p in keycloak_policies
	some rule in object.get(p.spec, "ingress", [])
	count(object.get(rule, "ports", [])) == 0
	msg := sprintf("%s: a rule of the NetworkPolicy of Keycloak admits every port", [label_c4])
}

deny contains msg if {
	some p in keycloak_policies
	some rule in object.get(p.spec, "ingress", [])
	count(object.get(rule, "from", [])) == 0
	msg := sprintf("%s: a rule of the NetworkPolicy of Keycloak admits every source", [label_c4])
}

# Every source is a pod selected by label, in a namespace that the rule names
# (the proxy of the gateway) or in this one (the API, the setup Job).
deny contains msg if {
	some p in keycloak_policies
	some rule in object.get(p.spec, "ingress", [])
	some from in object.get(rule, "from", [])
	not from.podSelector
	msg := sprintf("%s: a source of the NetworkPolicy of Keycloak is not a pod selected by label: %v", [label_c4, from])
}

admits_label(p, key, value) if {
	some rule in object.get(p.spec, "ingress", [])
	some from in object.get(rule, "from", [])
	from.podSelector.matchLabels[key] == value
}

admits_expression(p, key, value) if {
	some rule in object.get(p.spec, "ingress", [])
	some from in object.get(rule, "from", [])
	some expr in object.get(from.podSelector, "matchExpressions", [])
	expr.key == key
	value in expr.values
}

admits_pod(p, name) if admits_label(p, app_label, name)

admits_pod(p, name) if admits_expression(p, app_label, name)

deny contains msg if {
	some p in keycloak_policies
	not admits_pod(p, "api")
	msg := sprintf("%s: the NetworkPolicy of Keycloak does not admit the pods of the API, which will read its keys", [label_c4])
}

deny contains msg if {
	some p in keycloak_policies
	not admits_label(p, "gateway.envoyproxy.io/owning-gateway-name", "saas-b2b")
	msg := sprintf("%s: the NetworkPolicy of Keycloak does not admit the proxy of the gateway saas-b2b", [label_c4])
}

# Condition 5: the routes.
route_paths contains value if {
	some route in routes
	some rule in route.spec.rules
	some m in rule.matches
	value := m.path.value
}

deny contains msg if {
	some value in route_paths
	not value in routed_paths
	msg := sprintf("%s: the HTTPRoute of Keycloak sends %v to it; only %v are public paths", [label_c5, value, routed_paths])
}

deny contains msg if {
	some route in routes
	some rule in route.spec.rules
	some m in rule.matches
	m.path.type != "PathPrefix"
	msg := sprintf("%s: the HTTPRoute of Keycloak matches a path by %v, PathPrefix expected", [label_c5, m.path.type])
}

deny contains msg if {
	some route in routes
	some rule in route.spec.rules
	some ref in rule.backendRefs
	not ref.name == "keycloak"
	msg := sprintf("%s: the HTTPRoute of Keycloak sends traffic to %v, not to the Service keycloak", [label_c5, ref.name])
}

deny contains msg if {
	some route in routes
	not "localhost" in object.get(route.spec, "hostnames", [])
	msg := sprintf("%s: the HTTPRoute of Keycloak names no host localhost; the gateway would answer any Host", [label_c5])
}

# Condition 6: credentials by secretKeyRef.
secret_envs := {
	"KC_BOOTSTRAP_ADMIN_USERNAME": [admin_secret, "username"],
	"KC_BOOTSTRAP_ADMIN_PASSWORD": [admin_secret, "password"],
	"KC_DB_USERNAME": [db_secret, "username"],
	"KC_DB_PASSWORD": [db_secret, "password"],
}

deny contains msg if {
	some name, want in secret_envs
	count(statefulsets) == 1
	got := object.get(object.get(keycloak_env, name, {}), ["valueFrom", "secretKeyRef"], {})
	[object.get(got, "name", ""), object.get(got, "key", "")] != want
	msg := sprintf("%s: %s does not come from the key %v of the Secret %v by secretKeyRef", [label_c6, name, want[1], want[0]])
}

deny contains msg if {
	some name, _ in secret_envs
	count(statefulsets) == 1
	"value" in object.keys(object.get(keycloak_env, name, {}))
	msg := sprintf("%s: %s is given as a value", [label_c6, name])
}

# A known value as the value of an environment variable, or as a word of a
# command, in a container of the layer. A label or a name that spells one of
# them (app.kubernetes.io/name: keycloak) is not a credential.
deny contains msg if {
	some obj in workloads
	some c in all_containers(obj)
	some e in object.get(c, "env", [])
	regex.match(`(?i)(password|secret|token)`, e.name)
	e.value in known_values
	msg := sprintf("%s: %s container %s sets %s to the known value %v", [label_c6, describe(obj), c.name, e.name, e.value])
}

deny contains msg if {
	some obj in workloads
	some c in all_containers(obj)
	some word in array.concat(object.get(c, "command", []), object.get(c, "args", []))
	word in known_values
	msg := sprintf("%s: %s container %s has the known value %v as a word of its command", [label_c6, describe(obj), c.name, word])
}

# Condition 9: one replica, the queue bounded, Postgres open to Keycloak alone.
deny contains msg if {
	some sts in statefulsets
	sts.spec.replicas != 1
	msg := sprintf("%s: the StatefulSet keycloak has %v replicas; one only, or the NetworkPolicy of ports 7800 and 57800 becomes mandatory", [label_c9, sts.spec.replicas])
}

deny contains msg if {
	count(statefulsets) == 1
	not regex.match(`^[1-9][0-9]*$`, object.get(object.get(keycloak_env, "KC_HTTP_MAX_QUEUED_REQUESTS", {}), "value", ""))
	msg := sprintf("%s: KC_HTTP_MAX_QUEUED_REQUESTS is not a positive integer; the queue of requests is unbounded", [label_c9])
}

deny contains msg if {
	count(statefulsets) == 1
	object.get(object.get(keycloak_env, "KC_DB_URL_DATABASE", {}), "value", "") != "keycloak"
	msg := sprintf("%s: KC_DB_URL_DATABASE is not the database keycloak of its own", [label_c9])
}

postgres_policies := {p |
	some p in policies
	p.spec.podSelector.matchLabels[app_label] == "postgres"
}

deny contains msg if {
	count(statefulsets) == 1
	count(postgres_policies) != 1
	msg := sprintf("%s: expected one NetworkPolicy that admits the pods of Keycloak to Postgres, found %v", [label_c9, count(postgres_policies)])
}

deny contains msg if {
	some p in postgres_policies
	not admits_pod(p, "keycloak")
	msg := sprintf("%s: the NetworkPolicy on Postgres does not admit the pods of Keycloak", [label_c9])
}

deny contains msg if {
	some p in postgres_policies
	some rule in object.get(p.spec, "ingress", [])
	some port in object.get(rule, "ports", [])
	port.port != 5432
	msg := sprintf("%s: the NetworkPolicy on Postgres admits the port %v, 5432 only", [label_c9, port.port])
}

# Condition 11: requests and a limit.
deny contains msg if {
	some obj in workloads
	some c in all_containers(obj)
	not c.resources.requests.memory
	msg := sprintf("%s: %s container %s requests no memory", [label_c11, describe(obj), c.name])
}

deny contains msg if {
	some obj in workloads
	some c in all_containers(obj)
	not c.resources.limits.memory
	msg := sprintf("%s: %s container %s has no memory limit", [label_c11, describe(obj), c.name])
}

deny contains msg if {
	some sts in statefulsets
	some c in containers(sts)
	not c.resources.requests.cpu
	msg := sprintf("%s: %s container %s requests no CPU", [label_c11, describe(sts), c.name])
}

# The realm, read from its ConfigMap as the cluster gets it.
realms contains realm if {
	some cm in config_maps
	some _, text in cm.data
	realm := json.unmarshal(text)
}

deny contains msg if {
	count(config_maps) == 1
	count(realms) != 1
	msg := sprintf("%s: the ConfigMap of the realm holds %v realm files, one expected", [label_c8, count(realms)])
}

deny contains msg if {
	some realm in realms
	realm.realm != realm_name
	msg := sprintf("%s: the realm is called %v, %v expected", [label_c8, realm.realm, realm_name])
}

deny contains msg if {
	some realm in realms
	object.get(realm, "bruteForceProtected", false) != true
	msg := sprintf("%s: the realm %v does not turn brute-force detection on", [label_c7, realm.realm])
}

deny contains msg if {
	some realm in realms
	object.get(realm, "registrationAllowed", false) != true
	msg := sprintf("%s: the realm %v does not allow registration; no user is created in advance (question 5 of the ADR)", [label_c8, realm.realm])
}

deny contains msg if {
	some realm in realms
	some key in ["users", "credentials", "secret", "smtpServer", "identityProviders"]
	key in object.keys(realm)
	msg := sprintf("%s: the realm holds %v; the delivered realm holds no user, no credential and no secret", [label_c8, key])
}

deny contains msg if {
	some realm in realms
	walk(realm, [path, _])
	path[count(path) - 1] == "secret"
	msg := sprintf("%s: the realm holds a secret at %v", [label_c8, path])
}

deny contains msg if {
	some realm in realms
	walk(realm, [path, _])
	path[count(path) - 1] == "credentials"
	msg := sprintf("%s: the realm holds credentials at %v", [label_c8, path])
}

clients_of(realm) := {c.clientId: c | some c in object.get(realm, "clients", [])}

deny contains msg if {
	some realm in realms
	not front_client in object.keys(clients_of(realm))
	msg := sprintf("%s: the realm has no client %v", [label_c8, front_client])
}

deny contains msg if {
	some realm in realms
	front := clients_of(realm)[front_client]
	some flag, want in {
		"publicClient": true,
		"standardFlowEnabled": true,
		"directAccessGrantsEnabled": false,
		"implicitFlowEnabled": false,
		"serviceAccountsEnabled": false,
	}
	object.get(front, flag, null) != want
	msg := sprintf("%s: the client %v has %v at %v, %v expected", [label_c8, front_client, flag, object.get(front, flag, null), want])
}

deny contains msg if {
	some realm in realms
	front := clients_of(realm)[front_client]
	object.get(object.get(front, "attributes", {}), "pkce.code.challenge.method", "") != "S256"
	msg := sprintf("%s: the client %v does not require PKCE with S256", [label_c8, front_client])
}

deny contains msg if {
	some realm in realms
	front := clients_of(realm)[front_client]
	some field in ["redirectUris", "webOrigins"]
	some uri in object.get(front, field, [])
	not regex.match(`^https?://localhost:[0-9]{2,5}(/[A-Za-z0-9._~/-]*)?$`, uri)
	msg := sprintf("%s: the client %v lists %v in %v, which is not an exact address of the gateway on the loopback", [label_c8, front_client, uri, field])
}

deny contains msg if {
	some realm in realms
	front := clients_of(realm)[front_client]
	count(object.get(front, "redirectUris", [])) == 0
	msg := sprintf("%s: the client %v has no redirect URI", [label_c8, front_client])
}

audience_mappers(client) := {m |
	some m in object.get(client, "protocolMappers", [])
	m.protocolMapper == "oidc-audience-mapper"
}

deny contains msg if {
	some realm in realms
	front := clients_of(realm)[front_client]
	count(audience_mappers(front)) != 1
	msg := sprintf("%s: the client %v has %v oidc-audience-mapper, one expected", [label_c8, front_client, count(audience_mappers(front))])
}

deny contains msg if {
	some realm in realms
	front := clients_of(realm)[front_client]
	some m in audience_mappers(front)
	m.config["included.client.audience"] != api_client
	msg := sprintf("%s: the audience mapper of %v adds %v, %v expected", [label_c8, front_client, object.get(m.config, "included.client.audience", null), api_client])
}

deny contains msg if {
	some realm in realms
	front := clients_of(realm)[front_client]
	some m in audience_mappers(front)
	m.config["access.token.claim"] != "true"
	msg := sprintf("%s: the audience mapper of %v does not add the audience to the access token", [label_c8, front_client])
}

deny contains msg if {
	some realm in realms
	api := clients_of(realm)[api_client]
	some flag in ["standardFlowEnabled", "directAccessGrantsEnabled", "implicitFlowEnabled", "serviceAccountsEnabled"]
	object.get(api, flag, false) != false
	msg := sprintf("%s: the client %v of the API has %v on; it is only a name for the audience, with no flow and no secret", [label_c8, api_client, flag])
}

deny contains msg if {
	some realm in realms
	not api_client in object.keys(clients_of(realm))
	msg := sprintf("%s: the realm has no client %v, the audience of the API", [label_c8, api_client])
}

deny contains msg if {
	some realm in realms
	some c in object.get(realm, "clients", [])
	not c.clientId in {front_client, api_client}
	msg := sprintf("%s: the realm holds the client %v; the clients of tests are created by the tests (ADR-013, section on the tests)", [label_c8, c.clientId])
}

# Condition 7 for master: the setup Job turns brute-force detection on.
job_commands contains text if {
	some job in jobs
	some c in containers(job)
	some part in array.concat(object.get(c, "command", []), object.get(c, "args", []))
	text := part
}

deny contains msg if {
	count(jobs) == 1
	not regex.match(`bruteForceProtected=true`, concat("\n", job_commands))
	msg := sprintf("%s: the setup Job does not set bruteForceProtected=true on master", [label_c7])
}

deny contains msg if {
	count(jobs) == 1
	not regex.match(`update realms/master`, concat("\n", job_commands))
	msg := sprintf("%s: the setup Job does not update the realm master", [label_c7])
}

# The SMTP server of the realm app (ADR-014; guided tour, spec 001, T154). The
# realm file holds none (see the keys refused in the realm above): the setup
# Job sets it with kcadm.sh, on the line "update realms/app ... -s
# 'smtpServer={...}'", and it may only point the realm at Mailpit: the Service
# mailpit on 1025, no authentication, no TLS (Mailpit takes none, and its
# NetworkPolicy admits Keycloak on 1025 alone), a sender on a reserved domain
# so that no mail can mean a real address. No user, no password and no other key.
smtp_keys := {"host", "port", "from", "fromDisplayName", "auth", "ssl", "starttls"}

smtp_sender_pattern := `^[A-Za-z0-9._-]+@([A-Za-z0-9-]+\.)*(invalid|localhost)$`

app_smtp_lines contains line if {
	some line in split(concat("\n", job_commands), "\n")
	regex.match(`update realms/app .*smtpServer=\{`, line)
}

# The one conforming line is the only mention of smtpServer in the Job and the
# only update of the realm app: any other way to set it (a dotted key, a file or
# a body with -f or -b, a variable, a line cut by a backslash, a second update)
# would escape the checks of the object below.
job_lines := split(concat("\n", job_commands), "\n")

app_update_lines := [line | some line in job_lines; regex.match(`update realms/app( |$)`, line)]

smtp_mention_lines := [line | some line in job_lines; regex.match(`(?i)smtpserver`, line)]

deny contains msg if {
	count(jobs) == 1
	count(app_update_lines) != 1
	msg := sprintf("%s: expected exactly one update realms/app line in the setup Job, found %v", [label_smtp, count(app_update_lines)])
}

deny contains msg if {
	some line in smtp_mention_lines
	not line in app_smtp_lines
	msg := sprintf("%s: the setup Job mentions smtpServer outside its one update realms/app line: %v", [label_smtp, line])
}

deny contains msg if {
	some line in app_smtp_lines
	count(regex.find_all_string_submatch_n(`(?i)smtpserver`, line, -1)) > 1
	msg := sprintf("%s: the update realms/app line mentions smtpServer more than once: %v", [label_smtp, line])
}

deny contains msg if {
	some line in app_update_lines
	regex.match(` (-f|-b|--file|--body)( |=|$)`, line)
	msg := sprintf("%s: the update realms/app line takes a file or a body, which the policy cannot read: %v", [label_smtp, line])
}

smtp_configs contains cfg if {
	some line in app_smtp_lines
	some found in regex.find_all_string_submatch_n(`smtpServer=(\{[^}]*\})`, line, -1)
	cfg := json.unmarshal(found[1])
}

deny contains msg if {
	count(jobs) == 1
	count(app_smtp_lines) == 0
	msg := sprintf("%s: the setup Job does not set the smtpServer of the realm app (update realms/app ... -s 'smtpServer={...}'): the guided tour sends a mail from Keycloak to Mailpit", [label_smtp])
}

deny contains msg if {
	count(app_smtp_lines) > 0
	count(smtp_configs) == 0
	msg := sprintf("%s: the smtpServer of the realm app is not a JSON object that the policy can read", [label_smtp])
}

deny contains msg if {
	some cfg in smtp_configs
	object.get(cfg, "host", "") != "mailpit"
	msg := sprintf("%s: the SMTP host of the realm app is %v, the Service mailpit expected", [label_smtp, object.get(cfg, "host", null)])
}

deny contains msg if {
	some cfg in smtp_configs
	object.get(cfg, "port", "") != "1025"
	msg := sprintf("%s: the SMTP port of the realm app is %v, 1025 expected", [label_smtp, object.get(cfg, "port", null)])
}

deny contains msg if {
	some cfg in smtp_configs
	object.get(cfg, "auth", "") != "false"
	msg := sprintf("%s: SMTP authentication of the realm app is %v, \"false\" expected: Mailpit takes none, and no credential goes to the realm", [label_smtp, object.get(cfg, "auth", "unset")])
}

deny contains msg if {
	some cfg in smtp_configs
	some flag in ["ssl", "starttls"]
	object.get(cfg, flag, "") != "false"
	msg := sprintf("%s: SMTP TLS (%s) of the realm app is %v, \"false\" expected: the SMTP of Mailpit has no TLS", [label_smtp, flag, object.get(cfg, flag, "unset")])
}

deny contains msg if {
	some cfg in smtp_configs
	some key in object.keys(cfg)
	not key in smtp_keys
	msg := sprintf("%s: the realm app gets the SMTP key %v, which is not in %v: no user, no password, no token", [label_smtp, key, smtp_keys])
}

deny contains msg if {
	some cfg in smtp_configs
	not regex.match(smtp_sender_pattern, object.get(cfg, "from", ""))
	msg := sprintf("%s: the SMTP sender of the realm app is %v, an address on a reserved domain (.invalid or localhost) expected", [label_smtp, object.get(cfg, "from", null)])
}

# The Job reads the password of the administrator by KC_CLI_PASSWORD from the
# Secret, never as a value nor as an argument (condition 6).
deny contains msg if {
	some job in jobs
	some c in containers(job)
	some part in array.concat(object.get(c, "command", []), object.get(c, "args", []))
	regex.match(`--password`, part)
	msg := sprintf("%s: the setup Job gives a password in an argument; KC_CLI_PASSWORD comes from the Secret", [label_c6])
}

deny contains msg if {
	some job in jobs
	some c in containers(job)
	some e in c.env
	e.name == "KC_CLI_PASSWORD"
	not e.valueFrom.secretKeyRef.name == admin_secret
	msg := sprintf("%s: KC_CLI_PASSWORD of the setup Job does not come from the Secret %v", [label_c6, admin_secret])
}

deny contains msg if {
	some job in jobs
	some c in containers(job)
	some e in c.env
	e.name == "KC_CLI_PASSWORD"
	"value" in object.keys(e)
	msg := sprintf("%s: KC_CLI_PASSWORD of the setup Job is given as a value", [label_c6])
}

# --- Durations, rotation and sign-out (AU30; ADR-019, conditions 1 and 3) ----------
# The realm writes its durations and its rotation: no implicit default. The names are
# those of RealmRepresentation (Keycloak 26.8.2, read on 2026-12-01). The values are in
# seconds; the access token lives ten minutes at most, a session eight hours at most,
# and a refresh token is used once
# (revokeRefreshToken on, refreshTokenMaxReuse at 0).

label_au30 := "AU30 (ADR-019, conditions 1 and 3)"

max_access_token_seconds := 600

max_session_seconds := 28800

deny contains msg if {
	some realm in realms
	some field in ["accessTokenLifespan", "ssoSessionIdleTimeout", "ssoSessionMaxLifespan"]
	not is_number(object.get(realm, field, null))
	msg := sprintf("%s: the realm %v does not write %v, in seconds", [label_au30, realm.realm, field])
}

deny contains msg if {
	some realm in realms
	lifespan := object.get(realm, "accessTokenLifespan", null)
	is_number(lifespan)
	not lifespan > 0
	msg := sprintf("%s: accessTokenLifespan is %v, a positive number of seconds is expected", [label_au30, lifespan])
}

deny contains msg if {
	some realm in realms
	lifespan := object.get(realm, "accessTokenLifespan", null)
	is_number(lifespan)
	lifespan > max_access_token_seconds
	msg := sprintf("%s: accessTokenLifespan is %v seconds, %v at most (a token in the memory of the page is lost with it)", [label_au30, lifespan, max_access_token_seconds])
}

deny contains msg if {
	some realm in realms
	lifespan := object.get(realm, "ssoSessionMaxLifespan", null)
	is_number(lifespan)
	not lifespan > 0
	msg := sprintf("%s: ssoSessionMaxLifespan is %v, a positive number of seconds is expected", [label_au30, lifespan])
}

deny contains msg if {
	some realm in realms
	lifespan := object.get(realm, "ssoSessionMaxLifespan", null)
	is_number(lifespan)
	lifespan > max_session_seconds
	msg := sprintf("%s: ssoSessionMaxLifespan is %v seconds, %v at most (a working day, then a new sign-in)", [label_au30, lifespan, max_session_seconds])
}

deny contains msg if {
	some realm in realms
	object.get(realm, "revokeRefreshToken", null) != true
	msg := sprintf("%s: the realm %v does not set revokeRefreshToken to true: a refresh token must be rotated", [label_au30, realm.realm])
}

deny contains msg if {
	some realm in realms
	object.get(realm, "refreshTokenMaxReuse", null) != 0
	msg := sprintf("%s: the realm %v does not set refreshTokenMaxReuse to 0: a refresh token must be used once", [label_au30, realm.realm])
}

# The addresses where a sign-out may return, exact like the redirect addresses; Keycloak
# joins them with ## (the attribute post.logout.redirect.uris of the client).
deny contains msg if {
	some realm in realms
	front := clients_of(realm)[front_client]
	value := object.get(object.get(front, "attributes", {}), "post.logout.redirect.uris", "")
	not valid_sign_out_addresses(value)
	msg := sprintf("%s: the client %v does not list exact loopback addresses in post.logout.redirect.uris (separated by ##)", [label_au30, front_client])
}

valid_sign_out_addresses(value) if {
	value != ""
	addresses := split(value, "##")
	every address in addresses {
		regex.match(`^https?://localhost:[0-9]{2,5}(/[A-Za-z0-9._~/-]*)?$`, address)
	}
}
