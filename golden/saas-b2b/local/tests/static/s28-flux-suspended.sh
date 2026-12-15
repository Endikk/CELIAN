#!/usr/bin/env bash
# control: S28
# carries: FR-006; ADR-010, question 1; research RS-14
#
# Flux in the standard profile reconciles nothing, as long as question 1 of
# ADR-010 (what Flux reads in the local cluster) stays open. It renders local/gitops
# with the Kustomize of kubectl, then local/policy/flux_suspended.rego reads
# it: spec.suspend: true on every Kustomization, and no source object
# delivered. The suspended binding is the blueprint decision of 2026-11-21.
set -uo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)"
CDPATH='' cd -- "$root" || exit 2
# shellcheck disable=SC1091 # sourced file, checked on its own
. tests/tools/need-tool.sh || exit 1

for tool in conftest kubectl; do
  need_tool "$tool" "S28 renders local/gitops with kubectl kustomize and reads it with conftest."
done
if [ ! -f local/gitops/kustomization.yaml ]; then
  echo "local/gitops/kustomization.yaml is missing: the suspended binding of Flux is not written yet (spec 001, T143)." >&2
  exit 1
fi

work="$(mktemp -d)" || exit 2
trap 'rm -rf "${work:?}"' EXIT
if ! kubectl kustomize local/gitops >"$work/gitops.yaml" 2>"$work/gitops.err"; then
  echo "kubectl kustomize local/gitops failed:" >&2
  cat "$work/gitops.err" >&2
  exit 1
fi

conftest verify --no-color --policy local/policy --namespace flux_suspended || exit 1
conftest test --no-color --combine --policy local/policy --namespace flux_suspended "$work/gitops.yaml" || exit 1
echo "The binding of Flux is suspended and no source is delivered."
