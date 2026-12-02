# S10, Flux part: what the local layer installs of Flux and binds to the
# cluster keeps the conditions 3 and 6 of ADR-010 (spec 001, plan, matrix S10;
# FR-006, FR-012; research RS-14):
# - the controllers are the four of the decision of step 12, source,
#   kustomize, helm and notification, and no other one (T139);
# - condition 3, lock-down of the controllers (Flux documentation,
#   "Multi-tenancy lockdown", read on 2026-11-30): kustomize-controller,
#   helm-controller and notification-controller run with
#   --no-cross-namespace-refs=true, kustomize-controller with
#   --no-remote-bases=true, kustomize-controller and helm-controller with
#   --default-service-account=<name>, so that a Kustomization or a HelmRelease
#   with no service account of its own gets the one of its namespace, which
#   has no right;
# - condition 3, binding: every Kustomization names a serviceAccountName; no
#   binding object of the layer (local/gitops) points at cluster-admin, and
#   the rights it gives stay in the namespace of the application, with no
#   wildcard, no Secret, no Role nor RoleBinding. The one cluster-wide rule is
#   a ClusterRole on the namespaces, bound to its own namespace by name;
# - the only binding to cluster-admin in what Flux installs is the one of the
#   manifest itself, cluster-reconciler, for kustomize-controller and
#   helm-controller (ADR-010, condition 3, precision of the architect: the
#   controllers keep the rights of their manifest). Any other one is refused;
# - no "auth: token" anywhere (condition 4): no identifier of a Git forge in
#   the layer.
# Images by digest (condition 6) are S01's.
#
# Input: the files given to `conftest test --combine`, one entry per YAML
# document (research RS-18): local/tests/static/s10-flux-binding.sh renders
# local/flux and local/gitops with the Kustomize of kubectl, into files named
# flux.yaml and gitops.yaml; the path tells the two apart.
package flux_binding

label := "S10 (FR-006, FR-012; ADR-010, conditions 3 and 4)"

namespace := "flux-system"

controllers := {"source-controller", "kustomize-controller", "helm-controller", "notification-controller"}

needs_no_cross_namespace_refs := {"kustomize-controller", "helm-controller", "notification-controller"}

needs_default_service_account := {"kustomize-controller", "helm-controller"}

# The environment that the binding serves: the namespace of the application.
app_namespace := "saas-b2b"

objects contains [path, obj] if {
	some file in input
	obj := file.contents
	is_object(obj)
	path := file.path
}

in_flux(path) if endswith(path, "flux.yaml")

in_gitops(path) if endswith(path, "gitops.yaml")

describe(obj) := sprintf("%v %v", [object.get(obj, "kind", null), object.get(object.get(obj, "metadata", {}), "name", null)])

deployments[name] := obj if {
	some [path, obj] in objects
	in_flux(path)
	obj.kind == "Deployment"
	obj.metadata.namespace == namespace
	name := obj.metadata.name
}

container_args(obj) := args if {
	args := obj.spec.template.spec.containers[0].args
} else := []

deny contains msg if {
	count([1 | some [path, _] in objects; in_flux(path)]) == 0
	msg := sprintf("%s: no object of Flux among the checked files (local/flux not rendered)", [label])
}

deny contains msg if {
	count([1 | some [path, _] in objects; in_gitops(path)]) == 0
	msg := sprintf("%s: no binding object among the checked files (local/gitops not rendered)", [label])
}

deny contains msg if {
	some name, _ in deployments
	not name in controllers
	msg := sprintf("%s: the Deployment %s runs in %s, and only the four controllers of the decision of step 12 are installed (source, kustomize, helm, notification)", [label, name, namespace])
}

deny contains msg if {
	some name in controllers
	not deployments[name]
	msg := sprintf("%s: the controller %s is missing from the render of Flux", [label, name])
}

deny contains msg if {
	some name in needs_no_cross_namespace_refs
	obj := deployments[name]
	not "--no-cross-namespace-refs=true" in container_args(obj)
	msg := sprintf("%s: %s does not run with --no-cross-namespace-refs=true, so a Kustomization could use a source of another namespace (condition 3)", [label, name])
}

deny contains msg if {
	obj := deployments["kustomize-controller"]
	not "--no-remote-bases=true" in container_args(obj)
	msg := sprintf("%s: kustomize-controller does not run with --no-remote-bases=true, so a Kustomization could pull a remote base past the checked sums (condition 3)", [label])
}

deny contains msg if {
	some name in needs_default_service_account
	obj := deployments[name]
	count([arg | some arg in container_args(obj); regex.match(`^--default-service-account=.+$`, arg)]) == 0
	msg := sprintf("%s: %s has no --default-service-account=<name>, so an object without a service account would run with the rights of the controller (condition 3)", [label, name])
}

kustomizations contains [path, obj] if {
	some [path, obj] in objects
	obj.kind == "Kustomization"
	startswith(object.get(obj, "apiVersion", ""), "kustomize.toolkit.fluxcd.io/")
}

deny contains msg if {
	some [path, obj] in kustomizations
	in_gitops(path)
	account := object.get(object.get(obj, "spec", {}), "serviceAccountName", "")
	account == ""
	msg := sprintf("%s: %s has no spec.serviceAccountName, so it would run with the account of the controller (condition 3)", [label, describe(obj)])
}

deny contains msg if {
	count([1 | some [path, _] in kustomizations; in_gitops(path)]) == 0
	count([1 | some [path, _] in objects; in_gitops(path)]) > 0
	msg := sprintf("%s: local/gitops holds no Kustomization: the binding is missing (research RS-14)", [label])
}

# Every service account that a Kustomization names exists in the binding.
deny contains msg if {
	some [path, obj] in kustomizations
	in_gitops(path)
	account := object.get(object.get(obj, "spec", {}), "serviceAccountName", "")
	account != ""
	not service_account_exists(account, object.get(obj.metadata, "namespace", ""))
	msg := sprintf("%s: %s names the service account %s, which local/gitops does not define in the same namespace", [label, describe(obj), account])
}

service_account_exists(name, ns) if {
	some [path, obj] in objects
	in_gitops(path)
	obj.kind == "ServiceAccount"
	obj.metadata.name == name
	object.get(obj.metadata, "namespace", "") == ns
}

# Bindings of the layer.
binding_kinds := {"RoleBinding", "ClusterRoleBinding"}

deny contains msg if {
	some [path, obj] in objects
	in_gitops(path)
	obj.kind in binding_kinds
	obj.roleRef.name == "cluster-admin"
	msg := sprintf("%s: %s binds cluster-admin: the reconciliation of an environment would write everywhere (condition 3)", [label, describe(obj)])
}

deny contains msg if {
	some [path, obj] in objects
	in_flux(path)
	obj.kind in binding_kinds
	obj.roleRef.name == "cluster-admin"
	obj.metadata.name != "cluster-reconciler"
	msg := sprintf("%s: %s binds cluster-admin in what Flux installs; only cluster-reconciler of the manifest does (condition 3, precision of the architect)", [label, describe(obj)])
}

deny contains msg if {
	some [path, obj] in objects
	in_flux(path)
	obj.kind == "ClusterRoleBinding"
	obj.metadata.name == "cluster-reconciler"
	some subject in obj.subjects
	not subject.name in needs_default_service_account
	msg := sprintf("%s: cluster-reconciler binds cluster-admin to %s, which is neither kustomize-controller nor helm-controller", [label, subject.name])
}

deny contains msg if {
	some [path, obj] in objects
	in_gitops(path)
	obj.kind == "RoleBinding"
	obj.metadata.namespace != app_namespace
	msg := sprintf("%s: %s sits in the namespace %s: the rights of the binding stay in %s (condition 3)", [label, describe(obj), obj.metadata.namespace, app_namespace])
}

rule_lists(obj) := obj.rules if {
	obj.kind in {"Role", "ClusterRole"}
} else := []

deny contains msg if {
	some [path, obj] in objects
	in_gitops(path)
	some rule in rule_lists(obj)
	some field in ["apiGroups", "resources", "verbs"]
	"*" in object.get(rule, field, [])
	msg := sprintf("%s: %s has a wildcard in %s of one of its rules (condition 3)", [label, describe(obj), field])
}

deny contains msg if {
	some [path, obj] in objects
	in_gitops(path)
	some rule in rule_lists(obj)
	some resource in object.get(rule, "resources", [])
	resource in {"secrets", "roles", "rolebindings", "clusterroles", "clusterrolebindings", "serviceaccounts/token"}
	msg := sprintf("%s: %s gives rights on %s: Flux never handles a Secret of the repository (S03), and the binding does not grant rights (condition 3)", [label, describe(obj), resource])
}

# The one cluster-wide rule: the namespace of the application, by name.
deny contains msg if {
	some [path, obj] in objects
	in_gitops(path)
	obj.kind == "ClusterRole"
	some rule in obj.rules
	not rule.resources == ["namespaces"]
	msg := sprintf("%s: %s gives a cluster-wide right on %v: a ClusterRole of the binding concerns the namespaces alone, each by name (condition 3)", [label, describe(obj), object.get(rule, "resources", [])])
}

deny contains msg if {
	some [path, obj] in objects
	in_gitops(path)
	obj.kind == "ClusterRole"
	some rule in obj.rules
	rule.resources == ["namespaces"]
	count(object.get(rule, "resourceNames", [])) == 0
	msg := sprintf("%s: %s gives a right on every namespace: name the namespace of the application in resourceNames (condition 3)", [label, describe(obj)])
}

deny contains msg if {
	some [path, obj] in objects
	in_gitops(path)
	obj.kind == "ClusterRole"
	some rule in obj.rules
	rule.resources == ["namespaces"]
	some verb in rule.verbs
	verb in {"create", "delete", "deletecollection"}
	msg := sprintf("%s: %s lets the binding %s a namespace: it patches the namespace of the application and nothing more (condition 3)", [label, describe(obj), verb])
}

# "auth: token" anywhere, as a key and a value (condition 4).
token_auth(node) if {
	walk(node, [_, value])
	is_object(value)
	value.auth == "token"
}

deny contains msg if {
	some [path, obj] in objects
	token_auth(obj)
	msg := sprintf("%s: %s in %s holds \"auth: token\": the layer carries no identifier of a Git forge (condition 4)", [label, describe(obj), path])
}
