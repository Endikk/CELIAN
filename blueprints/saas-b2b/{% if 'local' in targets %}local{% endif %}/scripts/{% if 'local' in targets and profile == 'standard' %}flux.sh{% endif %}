#!/usr/bin/env bash
# Flux of the standard profile (spec 001, step 12, T143 and T145; ADR-010;
# research RS-14; contracts/task-cli.md).
#
# Usage: bash local/scripts/flux.sh check | up | suspend
#   check    the files of the layer are there and the vendored manifest of
#            Flux matches its SHA-256 (platform.sh sums); calls no kubectl and
#            creates nothing: task up runs it before it creates the cluster,
#            in the standard profile
#   up       applies, from the files of the repository only (ADR-004,
#            condition 4), the render of local/flux (the vendored manifest
#            with its four controllers, its lock-down options and its images by
#            digest), waits until the CRDs are established and the four
#            controllers available, then applies local/gitops, the binding of
#            the local environment, suspended. The binding is applied with
#            --force-conflicts, so that a task up puts back to sleep a binding
#            that someone woke by hand: task up owns it
#   suspend  puts to sleep every Kustomization of flux-system, if there is
#            one: task app:down runs it first (contracts/task-cli.md). Without
#            Flux in the cluster, it says so and succeeds
#
# Every kubectl call goes through kube of lib/local-env.sh, which names the
# kubeconfig of the project and its context (S19). Everything is applied
# server-side, like the platform. Nothing here creates or removes a
# container, a network or a volume.
set -euo pipefail

here="${BASH_SOURCE[0]}"
case "$here" in
  */*) here="${here%/*}" ;;
  *) here="." ;;
esac
# shellcheck disable=SC1091 # lib/local-env.sh is checked on its own
. "$here/lib/local-env.sh"
# shellcheck disable=SC1091 # lib/pull-wait.sh is checked on its own
. "$here/lib/pull-wait.sh"
root="$(CDPATH='' cd -- "$here/../.." && pwd -P)"

readonly FLUX_NAMESPACE="flux-system"
readonly FLUX_DIR="$root/local/flux"
readonly GITOPS_DIR="$root/local/gitops"
readonly VENDORED="$root/local/vendor/flux"
readonly CONTROLLERS="source-controller kustomize-controller helm-controller notification-controller"
readonly KUSTOMIZATION_CRD="kustomizations.kustomize.toolkit.fluxcd.io"
# How long the CRDs get to be established, and how long a controller may go
# without progress: the node pulls four images of ghcr.io through the mirror,
# 258.1 MB in amd64 for the default four (BENCH-009), the first time. The wait
# for a controller follows the pull, however slow (lib/pull-wait.sh, E17-1): on
# the relevé of 2026-12-01 a fixed 300 s ended it twice at 2.7 to 6.1 Mbit/s.
readonly CRD_WAIT="60s"
readonly CONTROLLER_WAIT_SECONDS=300

die() {
  printf 'flux: %s\n' "$1" >&2
  exit 1
}

check() {
  local file
  for file in "$FLUX_DIR/kustomization.yaml" "$GITOPS_DIR/kustomization.yaml" "$GITOPS_DIR/service-account.yaml" \
    "$GITOPS_DIR/rbac.yaml" "$GITOPS_DIR/binding.yaml" "$VENDORED/install.yaml" "$VENDORED/kustomization.yaml"; do
    [ -f "$file" ] || die "${file#"$root"/} is missing. Restore it from the repository. Nothing was applied."
  done
  bash "$here/platform.sh" sums
}

up() {
  local controller
  check
  kube apply --server-side -k "$FLUX_DIR" >/dev/null ||
    die "Flux was not applied; the messages of kubectl are above."
  kube wait --for=condition=Established --timeout="$CRD_WAIT" crd --selector app.kubernetes.io/part-of=flux >/dev/null ||
    die "the CRDs of Flux are not established within $CRD_WAIT. Run task down, then task up."
  for controller in $CONTROLLERS; do
    if ! wait_rollout "$FLUX_NAMESPACE" "deployment/$controller" "$CONTROLLER_WAIT_SECONDS" flux; then
      die "the controller $controller is not available: no progress for $CONTROLLER_WAIT_SECONDS s, or the pull messages above. Run task up again. Look at its pods: kubectl --kubeconfig $KUBECONFIG_FILE --context $KUBE_CONTEXT --namespace $FLUX_NAMESPACE get pods."
    fi
  done
  kube apply --server-side --force-conflicts -k "$GITOPS_DIR" >/dev/null ||
    die "the binding of Flux was not applied; the messages of kubectl are above."
  printf 'Flux: the four controllers are available in %s; the binding of the local environment is applied, suspended.\n' "$FLUX_NAMESPACE"
}

suspend() {
  local crd names name count=0
  crd="$(kube get crd "$KUSTOMIZATION_CRD" --ignore-not-found --output name)" ||
    die "cannot read the CRDs of the cluster; the messages of kubectl are above."
  if [ -z "$crd" ]; then
    printf 'Flux: not installed in this cluster, no binding to suspend.\n'
    return 0
  fi
  names="$(kube --namespace "$FLUX_NAMESPACE" get "$KUSTOMIZATION_CRD" --output 'jsonpath={range .items[*]}{.metadata.name}{"\n"}{end}')" ||
    die "cannot read the Kustomizations of $FLUX_NAMESPACE; the messages of kubectl are above."
  while IFS= read -r name; do
    [ -n "$name" ] || continue
    kube --namespace "$FLUX_NAMESPACE" patch "$KUSTOMIZATION_CRD" "$name" --type merge --patch '{"spec":{"suspend":true}}' >/dev/null ||
      die "the Kustomization $name was not suspended; the messages of kubectl are above."
    count=$((count + 1))
  done < <(printf '%s\n' "$names")
  printf 'Flux: %s binding(s) of %s suspended; the application is removed next.\n' "$count" "$FLUX_NAMESPACE"
}

case "${1:-}" in
  check) check ;;
  up) up ;;
  suspend) suspend ;;
  *) die "usage: bash local/scripts/flux.sh check | up | suspend" ;;
esac
