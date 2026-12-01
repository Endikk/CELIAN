# Tests of S28 (flux_suspended.rego), run by `conftest verify`.
package flux_suspended

kustomization(suspend) := {
	"path": "/tmp/gitops.yaml",
	"contents": {
		"apiVersion": "kustomize.toolkit.fluxcd.io/v1",
		"kind": "Kustomization",
		"metadata": {"name": "local", "namespace": "flux-system"},
		"spec": {"suspend": suspend},
	},
}

test_s28_suspended_binding_without_source_passes if {
	count(deny) == 0 with input as [kustomization(true)]
}

test_s28_active_binding_refused if {
	some msg in deny with input as [kustomization(false)]
	contains(msg, "is not suspended")
}

test_s28_binding_without_suspend_field_refused if {
	bare := {
		"path": "/tmp/gitops.yaml",
		"contents": {
			"apiVersion": "kustomize.toolkit.fluxcd.io/v1",
			"kind": "Kustomization",
			"metadata": {"name": "local"},
			"spec": {},
		},
	}
	some msg in deny with input as [bare]
	contains(msg, "is not suspended")
}

test_s28_one_active_among_suspended_refused if {
	second := object.union(kustomization(false), {"contents": {"metadata": {"name": "staging"}}})
	some msg in deny with input as [kustomization(true), second]
	contains(msg, "Kustomization staging is not suspended")
}

test_s28_helm_release_must_sleep_too if {
	release := {
		"path": "/tmp/gitops.yaml",
		"contents": {
			"apiVersion": "helm.toolkit.fluxcd.io/v2",
			"kind": "HelmRelease",
			"metadata": {"name": "chart"},
			"spec": {},
		},
	}
	some msg in deny with input as [kustomization(true), release]
	contains(msg, "HelmRelease chart is not suspended")
}

test_s28_git_repository_refused if {
	source := {
		"path": "/tmp/gitops.yaml",
		"contents": {
			"apiVersion": "source.toolkit.fluxcd.io/v1",
			"kind": "GitRepository",
			"metadata": {"name": "saas-b2b"},
			"spec": {},
		},
	}
	some msg in deny with input as [kustomization(true), source]
	contains(msg, "delivers the source GitRepository saas-b2b")
}

test_s28_oci_repository_refused if {
	source := {
		"path": "/tmp/gitops.yaml",
		"contents": {
			"apiVersion": "source.toolkit.fluxcd.io/v1",
			"kind": "OCIRepository",
			"metadata": {"name": "saas-b2b"},
			"spec": {},
		},
	}
	some msg in deny with input as [kustomization(true), source]
	contains(msg, "OCIRepository")
}

test_s28_empty_render_refused if {
	some msg in deny with input as []
	contains(msg, "holds no Kustomization")
}

test_s28_other_objects_do_not_count_as_binding if {
	account := {
		"path": "/tmp/gitops.yaml",
		"contents": {"apiVersion": "v1", "kind": "ServiceAccount", "metadata": {"name": "reconciler-local"}},
	}
	some msg in deny with input as [account]
	contains(msg, "holds no Kustomization")
}
