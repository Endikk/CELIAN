# Tests of S10, Flux part (flux_binding.rego), run by `conftest verify`.
package flux_binding

lockdown := {
	"source-controller": [],
	"kustomize-controller": ["--no-cross-namespace-refs=true", "--no-remote-bases=true", "--default-service-account=default"],
	"helm-controller": ["--no-cross-namespace-refs=true", "--default-service-account=default"],
	"notification-controller": ["--no-cross-namespace-refs=true"],
}

deployment(name, args) := {
	"path": "/tmp/flux.yaml",
	"contents": {
		"apiVersion": "apps/v1",
		"kind": "Deployment",
		"metadata": {"name": name, "namespace": "flux-system"},
		"spec": {"template": {"spec": {"containers": [{"name": "manager", "args": args}]}}},
	},
}

valid_flux := [deployment(name, args) | some name, args in lockdown]

reconciler_binding := {
	"path": "/tmp/flux.yaml",
	"contents": {
		"apiVersion": "rbac.authorization.k8s.io/v1",
		"kind": "ClusterRoleBinding",
		"metadata": {"name": "cluster-reconciler"},
		"roleRef": {"kind": "ClusterRole", "name": "cluster-admin"},
		"subjects": [
			{"kind": "ServiceAccount", "name": "kustomize-controller", "namespace": "flux-system"},
			{"kind": "ServiceAccount", "name": "helm-controller", "namespace": "flux-system"},
		],
	},
}

kustomization := {
	"path": "/tmp/gitops.yaml",
	"contents": {
		"apiVersion": "kustomize.toolkit.fluxcd.io/v1",
		"kind": "Kustomization",
		"metadata": {"name": "local", "namespace": "flux-system"},
		"spec": {"serviceAccountName": "reconciler-local", "suspend": true},
	},
}

service_account := {
	"path": "/tmp/gitops.yaml",
	"contents": {
		"apiVersion": "v1",
		"kind": "ServiceAccount",
		"metadata": {"name": "reconciler-local", "namespace": "flux-system"},
	},
}

role := {
	"path": "/tmp/gitops.yaml",
	"contents": {
		"apiVersion": "rbac.authorization.k8s.io/v1",
		"kind": "Role",
		"metadata": {"name": "reconciler-local", "namespace": "saas-b2b"},
		"rules": [{"apiGroups": ["apps"], "resources": ["deployments"], "verbs": ["get", "patch"]}],
	},
}

role_binding := {
	"path": "/tmp/gitops.yaml",
	"contents": {
		"apiVersion": "rbac.authorization.k8s.io/v1",
		"kind": "RoleBinding",
		"metadata": {"name": "reconciler-local", "namespace": "saas-b2b"},
		"roleRef": {"kind": "Role", "name": "reconciler-local"},
		"subjects": [{"kind": "ServiceAccount", "name": "reconciler-local", "namespace": "flux-system"}],
	},
}

namespace_role := {
	"path": "/tmp/gitops.yaml",
	"contents": {
		"apiVersion": "rbac.authorization.k8s.io/v1",
		"kind": "ClusterRole",
		"metadata": {"name": "reconciler-local-namespace"},
		"rules": [{"apiGroups": [""], "resources": ["namespaces"], "resourceNames": ["saas-b2b"], "verbs": ["get", "patch"]}],
	},
}

valid_gitops := [kustomization, service_account, role, role_binding, namespace_role]

valid := array.concat(array.concat(valid_flux, [reconciler_binding]), valid_gitops)

without(items, name) := [item | some item in items; object.get(object.get(item.contents, "metadata", {}), "name", "") != name]

with_object(items, path, contents) := array.concat(items, [{"path": path, "contents": contents}])

test_s10_valid_render_passes if {
	count(deny) == 0 with input as valid
}

test_s10_extra_controller_refused if {
	extra := deployment("image-reflector-controller", [])
	some msg in deny with input as array.concat(valid, [extra])
	contains(msg, "image-reflector-controller")
}

test_s10_missing_controller_refused if {
	some msg in deny with input as without(valid, "helm-controller")
	contains(msg, "helm-controller is missing")
}

test_s10_kustomize_without_cross_namespace_option_refused if {
	broken := array.concat(without(valid, "kustomize-controller"), [deployment("kustomize-controller", ["--no-remote-bases=true", "--default-service-account=default"])])
	some msg in deny with input as broken
	contains(msg, "kustomize-controller does not run with --no-cross-namespace-refs=true")
}

test_s10_kustomize_without_remote_bases_option_refused if {
	broken := array.concat(without(valid, "kustomize-controller"), [deployment("kustomize-controller", ["--no-cross-namespace-refs=true", "--default-service-account=default"])])
	some msg in deny with input as broken
	contains(msg, "--no-remote-bases=true")
}

test_s10_helm_without_default_account_refused if {
	broken := array.concat(without(valid, "helm-controller"), [deployment("helm-controller", ["--no-cross-namespace-refs=true"])])
	some msg in deny with input as broken
	contains(msg, "helm-controller has no --default-service-account")
}

test_s10_default_account_without_value_refused if {
	broken := array.concat(without(valid, "helm-controller"), [deployment("helm-controller", ["--no-cross-namespace-refs=true", "--default-service-account="])])
	some msg in deny with input as broken
	contains(msg, "helm-controller has no --default-service-account")
}

test_s10_notification_without_cross_namespace_option_refused if {
	broken := array.concat(without(valid, "notification-controller"), [deployment("notification-controller", [])])
	some msg in deny with input as broken
	contains(msg, "notification-controller does not run with --no-cross-namespace-refs=true")
}

test_s10_kustomization_without_service_account_refused if {
	bare := {
		"path": "/tmp/gitops.yaml",
		"contents": {
			"apiVersion": "kustomize.toolkit.fluxcd.io/v1",
			"kind": "Kustomization",
			"metadata": {"name": "bare", "namespace": "flux-system"},
			"spec": {"suspend": true},
		},
	}
	some msg in deny with input as array.concat(valid, [bare])
	contains(msg, "Kustomization bare has no spec.serviceAccountName")
}

test_s10_kustomization_naming_unknown_account_refused if {
	lost := object.union(kustomization, {"contents": {"spec": {"serviceAccountName": "nobody"}}})
	some msg in deny with input as array.concat(without(valid, "local"), [lost])
	contains(msg, "names the service account nobody")
}

test_s10_cluster_admin_in_binding_refused if {
	admin := {
		"path": "/tmp/gitops.yaml",
		"contents": {
			"apiVersion": "rbac.authorization.k8s.io/v1",
			"kind": "ClusterRoleBinding",
			"metadata": {"name": "everything"},
			"roleRef": {"kind": "ClusterRole", "name": "cluster-admin"},
			"subjects": [{"kind": "ServiceAccount", "name": "reconciler-local", "namespace": "flux-system"}],
		},
	}
	some msg in deny with input as array.concat(valid, [admin])
	contains(msg, "binds cluster-admin")
}

test_s10_other_cluster_admin_in_flux_render_refused if {
	other := object.union(reconciler_binding, {"contents": {"metadata": {"name": "sneaky"}}})
	some msg in deny with input as array.concat(valid, [other])
	contains(msg, "only cluster-reconciler of the manifest does")
}

test_s10_cluster_reconciler_with_foreign_subject_refused if {
	widened := object.union(reconciler_binding, {"contents": {"subjects": [
		{"kind": "ServiceAccount", "name": "kustomize-controller", "namespace": "flux-system"},
		{"kind": "ServiceAccount", "name": "source-watcher", "namespace": "flux-system"},
	]}})
	some msg in deny with input as array.concat(without(valid, "cluster-reconciler"), [widened])
	contains(msg, "source-watcher")
}

test_s10_role_binding_in_another_namespace_refused if {
	foreign := object.union(role_binding, {"contents": {"metadata": {"name": "foreign", "namespace": "kube-system"}}})
	some msg in deny with input as array.concat(valid, [foreign])
	contains(msg, "the rights of the binding stay in saas-b2b")
}

test_s10_wildcard_refused if {
	wild := object.union(role, {"contents": {"metadata": {"name": "wild", "namespace": "saas-b2b"}, "rules": [{"apiGroups": [""], "resources": ["*"], "verbs": ["get"]}]}})
	some msg in deny with input as array.concat(valid, [wild])
	contains(msg, "wildcard in resources")
}

test_s10_secrets_refused if {
	secrets := object.union(role, {"contents": {"metadata": {"name": "secrets", "namespace": "saas-b2b"}, "rules": [{"apiGroups": [""], "resources": ["secrets"], "verbs": ["get"]}]}})
	some msg in deny with input as array.concat(valid, [secrets])
	contains(msg, "rights on secrets")
}

test_s10_cluster_wide_rule_outside_namespaces_refused if {
	wide := object.union(namespace_role, {"contents": {"metadata": {"name": "wide"}, "rules": [{"apiGroups": ["apps"], "resources": ["deployments"], "verbs": ["get"]}]}})
	some msg in deny with input as array.concat(valid, [wide])
	contains(msg, "concerns the namespaces alone")
}

test_s10_namespace_rule_without_names_refused if {
	open := object.union(namespace_role, {"contents": {"metadata": {"name": "open"}, "rules": [{"apiGroups": [""], "resources": ["namespaces"], "verbs": ["get", "patch"]}]}})
	some msg in deny with input as array.concat(valid, [open])
	contains(msg, "a right on every namespace")
}

test_s10_namespace_creation_refused if {
	creator := object.union(namespace_role, {"contents": {"metadata": {"name": "creator"}, "rules": [{"apiGroups": [""], "resources": ["namespaces"], "resourceNames": ["saas-b2b"], "verbs": ["create"]}]}})
	some msg in deny with input as array.concat(valid, [creator])
	contains(msg, "create a namespace")
}

test_s10_token_auth_refused if {
	token := {
		"path": "/tmp/gitops.yaml",
		"contents": {
			"apiVersion": "v1",
			"kind": "ConfigMap",
			"metadata": {"name": "git", "namespace": "flux-system"},
			"data": {},
			"spec": {"git": {"auth": "token"}},
		},
	}
	some msg in deny with input as array.concat(valid, [token])
	contains(msg, "auth: token")
}

test_s10_no_flux_render_refused if {
	some msg in deny with input as valid_gitops
	contains(msg, "local/flux not rendered")
}

test_s10_no_binding_refused if {
	some msg in deny with input as array.concat(valid_flux, [reconciler_binding])
	contains(msg, "local/gitops not rendered")
}
