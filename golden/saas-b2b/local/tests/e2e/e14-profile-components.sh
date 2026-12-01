#!/usr/bin/env bash
# control: E14
# carries: FR-006; ADR-010, question 3; research RS-14
#
# The components of each profile, on the environment that task up left
# (spec 001, T142; the layers that steps 15 and 16 enter extend it):
# - lite: no Flux. No namespace flux-system, no CRD of a toolkit.fluxcd.io
#   group, no pod that runs an image of Flux: the lite profile carries no GitOps
#   tool (answer of Lucas at GATE 1, ADR-010);
# - standard: Flux with its four controllers (source, kustomize, helm and
#   notification), each Deployment available, no other controller, the
#   binding of the local environment there and suspended (research RS-14,
#   decision of Lucas of 2026-11-21).
# The profile is the one that task up announces ("Profile: <name>: ..."), so
# the test holds for PROFILE=lite, PROFILE=standard, and the choice by memory.
set -uo pipefail
# shellcheck disable=SC1091 # lib/e2e.sh is checked on its own
. "$(dirname -- "${BASH_SOURCE[0]}")/lib/e2e.sh"

readonly FLUX_NAMESPACE="flux-system"
readonly FLUX_CONTROLLERS="helm-controller kustomize-controller notification-controller source-controller"

must_succeed up || e2e_finish

profile="$(printf '%s\n' "$OUTPUT" | sed -n 's/^Profile: \([a-z]*\)[,:].*$/\1/p' | head -n 1)"
case "$profile" in
  lite | standard) ;;
  *)
    fail "the output of task up announces no profile (\"Profile: lite\" or \"Profile: standard\")"
    show_output
    e2e_finish
    ;;
esac
printf 'note: profile %s.\n' "$profile"

flux_crds="$(kube_e2e get crd --output name 2>/dev/null | grep -c '\.toolkit\.fluxcd\.io$' || true)"
flux_images="$(kube_e2e get pods --all-namespaces \
  --output 'jsonpath={range .items[*]}{range .spec.containers[*]}{.image}{"\n"}{end}{end}' 2>/dev/null | grep -c '/fluxcd/' || true)"

if [ "$profile" = lite ]; then
  if kube_e2e get namespace "$FLUX_NAMESPACE" >/dev/null 2>&1; then
    fail "the lite profile left the namespace $FLUX_NAMESPACE: it carries no GitOps tool"
  fi
  [ "${flux_crds:-0}" -eq 0 ] || fail "the lite profile installed $flux_crds CRD(s) of Flux"
  [ "${flux_images:-0}" -eq 0 ] || fail "the lite profile runs $flux_images container(s) from an image of Flux"
  e2e_finish
  # e2e_finish returns when nothing failed: stop here, the checks below are the
  # standard profile's.
  exit 0
fi

# Standard: the four controllers and no other.
deployments="$(kube_e2e --namespace "$FLUX_NAMESPACE" get deployments --output 'jsonpath={range .items[*]}{.metadata.name}{"\n"}{end}' 2>/dev/null | LC_ALL=C sort | tr '\n' ' ' | sed 's/ $//')"
if [ "$deployments" != "$FLUX_CONTROLLERS" ]; then
  fail "the Deployments of $FLUX_NAMESPACE are \"$deployments\", the four controllers of the decision of step 12 are \"$FLUX_CONTROLLERS\" (research RS-14)"
fi
for name in $FLUX_CONTROLLERS; do
  available="$(kube_e2e --namespace "$FLUX_NAMESPACE" get deployment "$name" --output 'jsonpath={.status.conditions[?(@.type=="Available")].status}' 2>/dev/null)"
  [ "$available" = True ] || fail "the controller $name is not available (Available=$available)"
done
[ "${flux_crds:-0}" -gt 0 ] || fail "the standard profile installed no CRD of Flux"

# Every container of $FLUX_NAMESPACE runs a controller image by digest.
bad_images="$(kube_e2e --namespace "$FLUX_NAMESPACE" get pods \
  --output 'jsonpath={range .items[*]}{range .spec.containers[*]}{.image}{"\n"}{end}{end}' 2>/dev/null | grep -v -E '^ghcr\.io/fluxcd/(source|kustomize|helm|notification)-controller(:[A-Za-z0-9._-]+)?@sha256:[0-9a-f]{64}$' | grep . || true)"
[ -z "$bad_images" ] || fail "$FLUX_NAMESPACE runs images that are not the four controllers by digest: $(printf '%s' "$bad_images" | tr '\n' ' ')"

# The binding of the local environment is there, suspended, and delivers no source.
suspended="$(kube_e2e --namespace "$FLUX_NAMESPACE" get kustomizations.kustomize.toolkit.fluxcd.io --output 'jsonpath={range .items[*]}{.metadata.name}={.spec.suspend}{"\n"}{end}' 2>/dev/null | grep . || true)"
if [ -z "$suspended" ]; then
  fail "no Kustomization of Flux in $FLUX_NAMESPACE: the binding of the local environment is missing (research RS-14)"
else
  not_suspended="$(printf '%s\n' "$suspended" | grep -v '=true$' || true)"
  [ -z "$not_suspended" ] || fail "a Kustomization of Flux is not suspended: $(printf '%s' "$not_suspended" | tr '\n' ' ')"
fi
sources="$(kube_e2e get gitrepositories.source.toolkit.fluxcd.io,ocirepositories.source.toolkit.fluxcd.io,buckets.source.toolkit.fluxcd.io,helmrepositories.source.toolkit.fluxcd.io --all-namespaces --output name 2>/dev/null | grep . || true)"
[ -z "$sources" ] || fail "the standard profile delivers a source of Flux, and what Flux reads is not chosen (ADR-010, question 1): $(printf '%s' "$sources" | tr '\n' ' ')"

# The application is there too.
for deployment in "$E2E_API_DEPLOYMENT" "$E2E_FRONT_DEPLOYMENT"; do
  available="$(kube_e2e --namespace "$E2E_APP_NAMESPACE" get deployment "$deployment" --output 'jsonpath={.status.conditions[?(@.type=="Available")].status}' 2>/dev/null)"
  [ "$available" = True ] || fail "the Deployment $deployment of the application is not available in the standard profile"
done

e2e_finish
