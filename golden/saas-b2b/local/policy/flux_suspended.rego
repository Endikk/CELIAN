# S28: Flux in the standard profile reconciles nothing (spec 001, plan, matrix
# S28; FR-006; research RS-14; ADR-010, question 1; blueprint decision of
# 2026-11-21). The binding is delivered suspended, and no source object comes
# with it, as long as question 1 of ADR-010 stays open: what Flux reads on
# the local cluster is not chosen, and a choice made without the project team would put either a
# Git identifier on the machine or an unmeasured image in the profile.
# - every Kustomization and every HelmRelease of local/gitops has
#   spec.suspend: true. A suspended object reconciles nothing, and Flux
#   corrects no drift on it (Flux documentation, Kustomization, spec.suspend,
#   read on 2026-11-30), so task reload stays the only owner of the objects
#   of the application (ADR-010, question 3);
# - local/gitops delivers no source: no GitRepository, OCIRepository, Bucket,
#   HelmRepository, HelmChart nor ExternalArtifact, and no ArtifactGenerator;
# - at least one Kustomization is there: an empty render proves nothing.
#
# Input: the files given to `conftest test --combine`, one entry per YAML
# document (research RS-18): local/tests/static/s28-flux-suspended.sh renders
# local/gitops with the Kustomize of kubectl.
package flux_suspended

label := "S28 (FR-006; ADR-010, question 1; research RS-14)"

reconciled_kinds := {"Kustomization", "HelmRelease"}

source_kinds := {"GitRepository", "OCIRepository", "Bucket", "HelmRepository", "HelmChart", "ExternalArtifact", "ArtifactGenerator"}

objects contains obj if {
	some file in input
	obj := file.contents
	is_object(obj)
}

in_group(obj, suffix) if endswith(split(object.get(obj, "apiVersion", ""), "/")[0], suffix)

describe(obj) := sprintf("%v %v", [object.get(obj, "kind", null), object.get(object.get(obj, "metadata", {}), "name", null)])

reconciled(obj) if {
	obj.kind in reconciled_kinds
	in_group(obj, ".toolkit.fluxcd.io")
}

deny contains msg if {
	count([1 | some obj in objects; reconciled(obj)]) == 0
	msg := sprintf("%s: local/gitops holds no Kustomization: the suspended binding is missing", [label])
}

deny contains msg if {
	some obj in objects
	reconciled(obj)
	not object.get(object.get(obj, "spec", {}), "suspend", false) == true
	msg := sprintf("%s: %s is not suspended (spec.suspend: true): Flux would reconcile, and task reload stays the only owner of the objects of the application only while the binding sleeps", [label, describe(obj)])
}

deny contains msg if {
	some obj in objects
	obj.kind in source_kinds
	in_group(obj, ".fluxcd.io")
	msg := sprintf("%s: local/gitops delivers the source %s: what Flux reads in the local cluster stays open (ADR-010, question 1)", [label, describe(obj)])
}
