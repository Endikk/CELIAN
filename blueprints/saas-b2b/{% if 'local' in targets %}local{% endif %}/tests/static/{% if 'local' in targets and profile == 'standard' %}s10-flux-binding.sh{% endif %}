#!/usr/bin/env bash
# control: S10
# carries: FR-006, FR-012; ADR-010, conditions 3 and 4; research RS-14
#
# S10, Flux part (the RootSync part is gcp/tests/static/s10-rootsync.sh): what
# the local layer installs of Flux and binds to the cluster keeps the
# conditions of ADR-010. It renders local/flux, the vendored manifest with
# the four controllers, their lock-down options and their images by digest,
# and local/gitops, the binding objects, with the Kustomize of kubectl, then
# local/policy/flux_binding.rego reads both: the four controllers and no
# other, --no-cross-namespace-refs, --no-remote-bases and
# --default-service-account on the controllers that the Flux documentation
# names, a serviceAccountName on every Kustomization, no binding to
# cluster-admin in the objects of the layer, rights kept to the namespace of
# the application, no "auth: token".
set -uo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)"
CDPATH='' cd -- "$root" || exit 2
# shellcheck disable=SC1091 # sourced file, checked on its own
. tests/tools/need-tool.sh || exit 1

for tool in conftest kubectl; do
  need_tool "$tool" "S10 renders the Flux layer with kubectl kustomize and reads it with conftest."
done
for dir in local/flux local/gitops; do
  if [ ! -f "$dir/kustomization.yaml" ]; then
    echo "$dir/kustomization.yaml is missing: the Flux layer of the standard profile is not written yet (spec 001, T143)." >&2
    exit 1
  fi
done

work="$(mktemp -d)" || exit 2
trap 'rm -rf "${work:?}"' EXIT
for name in flux gitops; do
  if ! kubectl kustomize "local/$name" >"$work/$name.yaml" 2>"$work/$name.err"; then
    echo "kubectl kustomize local/$name failed:" >&2
    cat "$work/$name.err" >&2
    exit 1
  fi
done

conftest verify --no-color --policy local/policy --namespace flux_binding || exit 1
conftest test --no-color --combine --policy local/policy --namespace flux_binding "$work/flux.yaml" "$work/gitops.yaml" || exit 1
echo "The Flux layer keeps the lock-down of ADR-010, condition 3: local/flux and local/gitops rendered and read."
