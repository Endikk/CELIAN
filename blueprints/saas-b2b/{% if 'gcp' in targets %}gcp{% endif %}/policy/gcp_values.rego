# S31: the values of the gcp layer that the user writes after the first apply,
# and the producers of db-auth and cache-auth (spec 001, plan, matrix S31; contracts/layers.md,
# "app-config"; contracts/secrets.md; ADR-007, conditions 2 and 5; ADR-012;
# ADR-015, condition 7; research RS-16 and RS-12; tasks.md, gaps 95 and 128).
#
# The host of the database and the CA of Cloud SQL exist only after the apply,
# and Config Sync reads a manifest from Git. The values are written into three
# manifests of gcp/k8s/values/ by the person who applies, and reviewed in a
# pull request (research RS-16, "Hôte et CA des services managés"). Until the
# apply they are placeholders, which this policy accepts and which fail
# closed: a host under .invalid never resolves, and an empty CA bundle stops
# the API at start, with a message that names the file.
#
# - app-config: the closed list of the keys of contracts/layers.md, nothing
#   else, every value a string. DATABASE_SSL_MODE is VerifyCA or VerifyFull:
#   Disable, Allow and Prefer encrypt nothing or fall back, and Require
#   encrypts without checking the server (blueprint decision, 2026-11-26,
#   gap 95; Npgsql, security page). CACHE_TLS_MODE is VerifyCA or VerifyFull
#   as well: Disable is refused on gcp (gap 128). A host is a placeholder
#   under .invalid (RFC 6761) or a private IPv4 address of RFC 1918, nothing
#   else: the outputs of OpenTofu are addresses, and any other name, a public
#   one, localhost.localdomain, a name of a resolver that answers 127.0.0.1,
#   the metadata server, sends the connection elsewhere (security review of the
#   PR 87). No URL, no port.
# - no pod runs as the service account of the sync: an account that reads
#   the secrets of Secret Manager is not an account that a workload may take
#   (tasks.md, gap 205).
# - app-ca: one ConfigMap with the bundles of the two CAs, public by nature.
#   Each value is empty (placeholder) or one to four PEM certificates that
#   parse, each a CA. A private key inside is refused.
# - SecretProviderClass and SecretSync of db-auth and of cache-auth: the
#   producers of the Secrets on gcp (ADR-007; ADR-015, condition 18): same
#   name and same keys as on local (username and password for db-auth,
#   password alone for cache-auth), read from the secrets of Secret Manager
#   that OpenTofu declares, one for each key, at a version written as a
#   number. The project is a placeholder until the apply, and it is one
#   project for both classes. secretObject.type is Opaque: the page of Google
#   names Opaque, tls and docker-registry and does not say that
#   kubernetes.io/basic-auth, the type of db-auth on local, is accepted (read
#   on 2026-11-26); the test of ADR-007, condition 3, on GKE settles it.
#   cache-auth is Opaque on local too. The secret of cache-auth holds no
#   version until the token resource of the provider is published (tasks.md,
#   gap 225): the page of Google does not say what the sync does without a
#   version, and the volume of the API is not optional.
#
# Input: the render of gcp/k8s/prod given to `conftest test --combine`, one
# entry per YAML document with its `path` and parsed `contents`
# (gcp/tests/static/s31-gcp-values.sh).
package gcp_values

label := "S31 (FR-010; ADR-007, condition 5; ADR-012; ADR-015, condition 7; ADR-019)"

config_keys := {
	"DATABASE_HOST", "DATABASE_PORT", "DATABASE_NAME", "DATABASE_SSL_MODE",
	"CACHE_HOST", "CACHE_PORT", "CACHE_TLS_MODE", "CACHE_TLS_CA_FILE",
	"AUTH_MODE", "AUTH_ISSUER", "AUTH_AUDIENCE", "AUTH_KEYS_URI", "AUTH_KEYS_FORMAT",
}

ca_keys := {"database-ca.pem", "cache-ca.pem"}

# Where the common Deployment mounts app-ca (tasks.md, gap 197).
cache_ca_path := "/run/config/ca/cache-ca.pem"

tls_modes := {"verifyca", "verifyfull"}

objects contains [path, obj] if {
	some file in input
	path := file.path
	obj := file.contents
	is_object(obj)
}

describe(obj) := sprintf("%v %v", [object.get(obj, "kind", null), object.get(object.get(obj, "metadata", {}), "name", null)])

named(kind, name) := {[path, obj] |
	some [path, obj] in objects
	obj.kind == kind
	obj.metadata.name == name
}

app_namespaces contains name if {
	some [_, obj] in objects
	obj.kind == "Namespace"
	name := obj.metadata.name
}

# --- app-config ---------------------------------------------------------------

config_maps := named("ConfigMap", "app-config")

deny contains msg if {
	count(config_maps) != 1
	msg := sprintf("%s: %d ConfigMap app-config in the render, one expected (contracts/layers.md)", [label, count(config_maps)])
}

deny contains msg if {
	some [path, cm] in config_maps
	keys := {k | some k, _ in object.get(cm, "data", {})}
	missing := config_keys - keys
	count(missing) > 0
	msg := sprintf("%s: %s, app-config lacks the keys %v", [label, path, sort(missing)])
}

deny contains msg if {
	some [path, cm] in config_maps
	keys := {k | some k, _ in object.get(cm, "data", {})}
	extra := keys - config_keys
	count(extra) > 0
	msg := sprintf("%s: %s, app-config holds the keys %v, outside the closed list of contracts/layers.md", [label, path, sort(extra)])
}

deny contains msg if {
	some [path, cm] in config_maps
	some k, v in object.get(cm, "data", {})
	not is_string(v)
	msg := sprintf("%s: %s, app-config key %s is not a string", [label, path, k])
}

deny contains msg if {
	some [path, cm] in config_maps
	some k, _ in object.get(cm, "data", {})
	contains(lower(k), "password")
	msg := sprintf("%s: %s, app-config key %s names a password: app-config carries no secret", [label, path, k])
}

value_of(cm, key) := object.get(object.get(cm, "data", {}), key, "")

deny contains msg if {
	some [path, cm] in config_maps
	mode := value_of(cm, "DATABASE_SSL_MODE")
	not lower(mode) in tls_modes
	msg := sprintf("%s: %s, DATABASE_SSL_MODE is %q: VerifyCA or VerifyFull only on gcp (Disable, Allow and Prefer do not check the server, Require encrypts without checking it)", [label, path, mode])
}

deny contains msg if {
	some [path, cm] in config_maps
	mode := value_of(cm, "CACHE_TLS_MODE")
	not lower(mode) in tls_modes
	msg := sprintf("%s: %s, CACHE_TLS_MODE is %q: VerifyCA or VerifyFull only on gcp, TLS is on from the creation of the instance (ADR-015, condition 7)", [label, path, mode])
}

deny contains msg if {
	some [path, cm] in config_maps
	value_of(cm, "DATABASE_NAME") != "app"
	msg := sprintf("%s: %s, DATABASE_NAME is %q: the database that OpenTofu creates is app", [label, path, value_of(cm, "DATABASE_NAME")])
}

deny contains msg if {
	some [path, cm] in config_maps
	some key in ["DATABASE_PORT", "CACHE_PORT"]
	not port_ok(value_of(cm, key))
	msg := sprintf("%s: %s, %s is %q: a whole number from 1 to 65535", [label, path, key, value_of(cm, key)])
}

port_ok(value) if {
	regex.match(`^[1-9][0-9]{0,4}$`, value)
	to_number(value) <= 65535
}

deny contains msg if {
	some [path, cm] in config_maps
	some key in ["DATABASE_HOST", "CACHE_HOST"]
	not host_ok(value_of(cm, key))
	msg := sprintf("%s: %s, %s is %q: a placeholder under .invalid or a private IPv4 address (RFC 1918), nothing else: the outputs of OpenTofu are addresses, and any other name is a way to send the connection elsewhere", [label, path, key, value_of(cm, key)])
}

# .invalid is reserved by RFC 6761, section 6.4 (read on 2026-11-26): resolvers
# SHOULD return an immediate negative response and caching servers NXDOMAIN. A
# SHOULD, not a guarantee, so a placeholder that fails closed in practice.
placeholder := `^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+invalid$`

# Four octets, each from 0 to 255 without a leading zero.
octet := `(25[0-5]|2[0-4][0-9]|1[0-9][0-9]|[1-9]?[0-9])`

ipv4 := sprintf("^(%s\\.){3}%s$", [octet, octet])

host_ok(host) if regex.match(placeholder, host)

host_ok(host) if {
	regex.match(ipv4, host)
	some range in ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"]
	net.cidr_contains(range, host)
}

deny contains msg if {
	some [path, cm] in config_maps
	value_of(cm, "CACHE_TLS_CA_FILE") != cache_ca_path
	msg := sprintf("%s: %s, CACHE_TLS_CA_FILE is %q: %s, where the API finds app-ca (research RS-16)", [label, path, value_of(cm, "CACHE_TLS_CA_FILE"), cache_ca_path])
}

deny contains msg if {
	some [path, cm] in config_maps
	not cm.metadata.namespace in app_namespaces
	msg := sprintf("%s: %s, app-config is not in the namespace of the application %v", [label, path, app_namespaces])
}

# --- app-ca -------------------------------------------------------------------

ca_maps := named("ConfigMap", "app-ca")

deny contains msg if {
	count(ca_maps) != 1
	msg := sprintf("%s: %d ConfigMap app-ca in the render, one expected: it carries the CA of the database and of the cache", [label, count(ca_maps)])
}

deny contains msg if {
	some [path, cm] in ca_maps
	keys := {k | some k, _ in object.get(cm, "data", {})}
	keys != ca_keys
	msg := sprintf("%s: %s, app-ca holds the keys %v, %v expected", [label, path, sort(keys), sort(ca_keys)])
}

deny contains msg if {
	some [path, cm] in ca_maps
	count(object.get(cm, "binaryData", {})) > 0
	msg := sprintf("%s: %s, app-ca holds binaryData: PEM certificates are text, in data", [label, path])
}

deny contains msg if {
	some [path, cm] in ca_maps
	not cm.metadata.namespace in app_namespaces
	msg := sprintf("%s: %s, app-ca is not in the namespace of the application %v", [label, path, app_namespaces])
}

deny contains msg if {
	some [path, cm] in ca_maps
	some key, pem in object.get(cm, "data", {})
	contains(pem, "PRIVATE KEY")
	msg := sprintf("%s: %s, app-ca %s holds a private key", [label, path, key])
}

deny contains msg if {
	some [path, cm] in ca_maps
	some key, pem in object.get(cm, "data", {})
	trim_space(pem) != ""
	not contains(pem, "PRIVATE KEY")
	not parsed(pem)
	msg := sprintf("%s: %s, app-ca %s is not a PEM bundle that parses as X.509 certificates", [label, path, key])
}

parsed(pem) := crypto.x509.parse_certificates(pem)

deny contains msg if {
	some [path, cm] in ca_maps
	some key, pem in object.get(cm, "data", {})
	trim_space(pem) != ""
	certs := parsed(pem)
	not count(certs) in {1, 2, 3, 4}
	msg := sprintf("%s: %s, app-ca %s holds %d certificates, one to four expected", [label, path, key, count(certs)])
}

deny contains msg if {
	some [path, cm] in ca_maps
	some key, pem in object.get(cm, "data", {})
	some cert in parsed(pem)
	not cert.IsCA == true
	msg := sprintf("%s: %s, app-ca %s holds a certificate that is not a CA (subject %v): a server certificate pinned as the root would break at its rotation", [label, path, key, cert.Subject.CommonName])
}

# An expired CA fails every handshake: the bundle of the PR is refused, and a
# rotation brings the new certificate before the old one ends.
deny contains msg if {
	some [path, cm] in ca_maps
	some key, pem in object.get(cm, "data", {})
	some cert in parsed(pem)
	time.parse_rfc3339_ns(cert.NotAfter) <= time.now_ns()
	msg := sprintf("%s: %s, app-ca %s holds an expired certificate (subject %v, not after %v)", [label, path, key, cert.Subject.CommonName, cert.NotAfter])
}

# A warning, not a failure, less than a year before the end of a CA of the
# bundle: the rotation brings the new CA about five years before the current
# one ends (page "Manage in-transit encryption" of Memorystore for Valkey, read
# on 2026-11-30), and the bundle is then written again with every CA that the
# output lists (README, tasks.md, gap 227).
year_ns := 31536000000000000

warn contains msg if {
	some [path, cm] in ca_maps
	some key, pem in object.get(cm, "data", {})
	trim_space(pem) != ""
	some cert in parsed(pem)
	remaining := time.parse_rfc3339_ns(cert.NotAfter) - time.now_ns()
	remaining > 0
	remaining < year_ns
	msg := sprintf("%s: %s, app-ca %s holds a CA (subject %v) that ends in less than a year (not after %v): read the outputs again and install every CA they list", [label, path, key, cert.Subject.CommonName, cert.NotAfter])
}

# --- db-auth and cache-auth ---------------------------------------------------

# The Secrets that gcp produces, each by a SecretProviderClass and a SecretSync
# of its own name, and the keys of each (contracts/secrets.md). The two read
# the secrets of Secret Manager that gcp/envs/prod/ declares, one secret for each
# key, named <name>-<secret>-<key>.
auth_keys := {
	"db-auth": {"username", "password"},
	"cache-auth": {"password"},
}

provider_classes(name) := named("SecretProviderClass", name)

secret_syncs(name) := named("SecretSync", name)

all_secret_syncs := {[path, sync] |
	some name, _ in auth_keys
	some [path, sync] in secret_syncs(name)
}

# <name>-<key> of a secret of Secret Manager: the version is a number.
secret_pattern(name) := sprintf(
	`^projects/(PROJECT_ID|[a-z][a-z0-9-]{4,28}[a-z0-9])/secrets/[a-z][a-z0-9-]*-%s-(%s)/versions/[0-9]+$`,
	[name, concat("|", sort(auth_keys[name]))],
)

deny contains msg if {
	some name, _ in auth_keys
	count(provider_classes(name)) != 1
	msg := sprintf("%s: %d SecretProviderClass %s in the render, one expected (ADR-007)", [label, count(provider_classes(name)), name])
}

deny contains msg if {
	some name, _ in auth_keys
	count(secret_syncs(name)) != 1
	msg := sprintf("%s: %d SecretSync %s in the render, one expected: it produces the Secret %s (contracts/secrets.md)", [label, count(secret_syncs(name)), name, name])
}

deny contains msg if {
	some name, _ in auth_keys
	some [path, spc] in provider_classes(name)
	not spc.apiVersion == "secrets-store.csi.x-k8s.io/v1"
	msg := sprintf("%s: %s, %s has apiVersion %v, secrets-store.csi.x-k8s.io/v1 expected", [label, path, describe(spc), object.get(spc, "apiVersion", "unset")])
}

deny contains msg if {
	some name, _ in auth_keys
	some [path, spc] in provider_classes(name)
	not spc.spec.provider == "gke"
	msg := sprintf("%s: %s, %s has provider %v, gke expected", [label, path, describe(spc), object.get(object.get(spc, "spec", {}), "provider", "unset")])
}

spc_entries(spc) := yaml.unmarshal(spc.spec.parameters.secrets)

deny contains msg if {
	some name, _ in auth_keys
	some [path, spc] in provider_classes(name)
	not spc_entries(spc)
	msg := sprintf("%s: %s, %s has no parseable spec.parameters.secrets", [label, path, describe(spc)])
}

deny contains msg if {
	some name, keys in auth_keys
	some [path, spc] in provider_classes(name)
	entries := spc_entries(spc)
	paths := {e.path | some e in entries}
	paths != keys
	msg := sprintf("%s: %s, %s reads the paths %v, %v expected: the keys of %s", [label, path, describe(spc), sort(paths), sort(keys), name])
}

deny contains msg if {
	some name, _ in auth_keys
	some [path, spc] in provider_classes(name)
	some entry in spc_entries(spc)
	not regex.match(secret_pattern(name), entry.resourceName)
	msg := sprintf("%s: %s, %s has the resourceName %q: projects/<project>/secrets/<name>-%s-<key>/versions/<number>", [label, path, describe(spc), entry.resourceName, name])
}

deny contains msg if {
	some name, _ in auth_keys
	some [path, spc] in provider_classes(name)
	some entry in spc_entries(spc)
	regex.match(secret_pattern(name), entry.resourceName)
	not regex.match(sprintf("-%s-%s/versions/[0-9]+$", [name, entry.path]), entry.resourceName)
	msg := sprintf("%s: %s, %s reads %q into the path %v: each path takes the secret of its own key", [label, path, describe(spc), entry.resourceName, entry.path])
}

# The secrets of Secret Manager of the two Secrets live in one project, the
# variable project_id of the root: a project written in one class and left as
# a placeholder, or changed, in the other would split their producers.
projects contains project if {
	some name, _ in auth_keys
	some [_, spc] in provider_classes(name)
	some entry in spc_entries(spc)
	project := split(entry.resourceName, "/")[1]
}

deny contains msg if {
	count(projects) > 1
	msg := sprintf("%s: the SecretProviderClasses read secrets of %v, one project expected: the variable project_id of gcp/envs/prod/ holds all of them", [label, sort(projects)])
}

deny contains msg if {
	some name, _ in auth_keys
	some [path, spc] in provider_classes(name)
	not spc.metadata.namespace in app_namespaces
	msg := sprintf("%s: %s, %s is not in the namespace of the application %v", [label, path, describe(spc), app_namespaces])
}

deny contains msg if {
	some [path, sync] in all_secret_syncs
	not sync.apiVersion == "secret-sync.gke.io/v1"
	msg := sprintf("%s: %s, %s has apiVersion %v, secret-sync.gke.io/v1 expected", [label, path, describe(sync), object.get(sync, "apiVersion", "unset")])
}

deny contains msg if {
	some [path, sync] in all_secret_syncs
	not sync.metadata.namespace in app_namespaces
	msg := sprintf("%s: %s, %s is not in the namespace of the application %v: it must sit with its SecretProviderClass", [label, path, describe(sync), app_namespaces])
}

deny contains msg if {
	some name, _ in auth_keys
	some [path, sync] in secret_syncs(name)
	some [_, spc] in provider_classes(name)
	sync.metadata.namespace != spc.metadata.namespace
	msg := sprintf("%s: %s, %s is not in the namespace of its SecretProviderClass (page of Google: \"It must be the same namespace as the SecretProviderClass\")", [label, path, describe(sync)])
}

deny contains msg if {
	some name, _ in auth_keys
	some [path, sync] in secret_syncs(name)
	not sync.spec.secretProviderClassName == name
	msg := sprintf("%s: %s, %s reads the class %v, %s expected", [label, path, describe(sync), object.get(object.get(sync, "spec", {}), "secretProviderClassName", "unset"), name])
}

service_accounts contains name if {
	some [_, obj] in objects
	obj.kind == "ServiceAccount"
	name := obj.metadata.name
}

deny contains msg if {
	some [path, sync] in all_secret_syncs
	not sync.spec.serviceAccountName in service_accounts
	msg := sprintf("%s: %s, %s uses the service account %v, which is not in the render (ADR-007, condition 2: the secrets are read by one account)", [label, path, describe(sync), object.get(object.get(sync, "spec", {}), "serviceAccountName", "unset")])
}

# The accounts that a SecretSync acts as, and the pod specs of the render.
sync_accounts contains name if {
	some [_, sync] in all_secret_syncs
	name := sync.spec.serviceAccountName
}

pod_controllers := {"Deployment", "StatefulSet", "DaemonSet", "ReplicaSet", "Job"}

pod_specs contains [path, obj, spec] if {
	some [path, obj] in objects
	obj.kind in pod_controllers
	spec := obj.spec.template.spec
}

pod_specs contains [path, obj, spec] if {
	some [path, obj] in objects
	obj.kind == "CronJob"
	spec := obj.spec.jobTemplate.spec.template.spec
}

pod_specs contains [path, obj, spec] if {
	some [path, obj] in objects
	obj.kind == "Pod"
	spec := obj.spec
}

# The volumes of db-auth and cache-auth are not optional: with the Secret
# missing, which is the case of cache-auth until the token is written (tasks.md,
# gap 225), the pod does not start. An optional volume would let the API start
# without a password and fail open (ADR-015, complement of 2026-12-01).
deny contains msg if {
	some [path, obj, spec] in pod_specs
	some volume in object.get(spec, "volumes", [])
	volume.secret.secretName in object.keys(auth_keys)
	volume.secret.optional == true
	msg := sprintf("%s: %s, %s mounts the Secret %s with optional: true: the volume of a Secret of the contract is not optional, so that a missing Secret stops the pod", [label, path, describe(obj), volume.secret.secretName])
}

# No workload takes the account that reads Secret Manager, by either field
# (serviceAccount is the deprecated name of serviceAccountName).
deny contains msg if {
	some [path, obj, spec] in pod_specs
	some field in ["serviceAccountName", "serviceAccount"]
	account := spec[field]
	account in sync_accounts
	msg := sprintf("%s: %s, %s runs as the service account %s of the sync: the account that reads the secrets of Secret Manager is not one that a workload may take (ADR-007, condition 2)", [label, path, describe(obj), account])
}

deny contains msg if {
	some [path, sync] in all_secret_syncs
	not sync.spec.secretObject.type == "Opaque"
	msg := sprintf("%s: %s, %s has secretObject.type %v, Opaque expected until the test of ADR-007 (condition 3) shows another type accepted", [label, path, describe(sync), object.get(object.get(object.get(sync, "spec", {}), "secretObject", {}), "type", "unset")])
}

deny contains msg if {
	some name, keys in auth_keys
	some [path, sync] in secret_syncs(name)
	pairs := {[d.sourcePath, d.targetKey] | some d in sync.spec.secretObject.data}
	pairs != {[k, k] | some k in keys}
	msg := sprintf("%s: %s, %s maps %v: the Secret takes the keys %v, read from the paths of the same name (contracts/secrets.md)", [label, path, describe(sync), sort(pairs), sort(keys)])
}

# --- Authentication settings (AU50; ADR-019, conditions 4, 7, 8 and 11) ------------
# The gcp layer checks the tokens of Google (ADR-013): Enforce, the issuer
# of Google built on the project that is also the audience, and the address of the
# certificates that ADR-013 retains, over HTTPS. The placeholder PROJECT_ID passes:
# no token carries it, so the API refuses every token until the real project is
# written. Disabled, a Keycloak address and the local setting for HTTP are refused.

google_issuer_prefix := "https://securetoken.google.com/"

google_keys_prefix := "https://www.googleapis.com/"

deny contains msg if {
	some [path, cm] in config_maps
	mode := value_of(cm, "AUTH_MODE")
	mode != "Enforce"
	msg := sprintf("%s: %s, AUTH_MODE is %q: Enforce only on gcp, Disabled belongs to the lite profile of the local layer (ADR-019, condition 7)", [label, path, mode])
}

deny contains msg if {
	some [path, cm] in config_maps
	format := value_of(cm, "AUTH_KEYS_FORMAT")
	format != "x509"
	msg := sprintf("%s: %s, AUTH_KEYS_FORMAT is %q: Google publishes certificates, x509 (ADR-013)", [label, path, format])
}

deny contains msg if {
	some [path, cm] in config_maps
	uri := value_of(cm, "AUTH_KEYS_URI")
	not startswith(uri, google_keys_prefix)
	msg := sprintf("%s: %s, AUTH_KEYS_URI is %q: the keys of Google, over HTTPS, at %s (ADR-013, ADR-019 condition 11)", [label, path, uri, google_keys_prefix])
}

deny contains msg if {
	some [path, cm] in config_maps
	value_of(cm, "AUTH_AUDIENCE") == ""
	msg := sprintf("%s: %s, AUTH_AUDIENCE is empty: the audience is the identifier of the project (ADR-013)", [label, path])
}

deny contains msg if {
	some [path, cm] in config_maps
	issuer := value_of(cm, "AUTH_ISSUER")
	issuer != concat("", [google_issuer_prefix, value_of(cm, "AUTH_AUDIENCE")])
	msg := sprintf("%s: %s, AUTH_ISSUER is %q: %s followed by the project, the value of AUTH_AUDIENCE (ADR-013)", [label, path, issuer, google_issuer_prefix])
}
