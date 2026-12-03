#!/usr/bin/env bash
# control: E14
# carries: FR-006; ADR-010, question 3; ADR-014, conditions 5 and 15; research RS-14
#
# The components of each profile, on the environment that task up left
# (spec 001, T142 and T151; the layers that steps 15 and 16 enter extend it):
# - lite: no Flux. No namespace flux-system, no CRD of a toolkit.fluxcd.io
#   group, no pod that runs an image of Flux: the lite profile carries no GitOps
#   tool (blueprint decision at GATE 1, ADR-010);
# - standard: Flux with its four controllers (source, kustomize, helm and
#   notification), each Deployment available, no other controller, the
#   binding of the local environment there and suspended (research RS-14,
#   blueprint decision of 2026-11-21).
# Step 15 adds the identity layer: the lite profile has no StatefulSet keycloak
# and no Secret idp-admin nor idp-db; the standard profile has Keycloak Ready, by
# digest from quay.io, its Secrets and its route (ADR-013).
# Step 16 adds Mailpit (ADR-014, condition 15): none of its objects in lite, no Secret
#   mail-ui-auth, no pod that runs its image; in standard its Deployment is
#   available, by digest, with its Secret, its Service of type ClusterIP and
#   its route.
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
  # Nor does it carry an identity provider (step 15; ADR-013, question 1).
  if kube_e2e --namespace "$E2E_APP_NAMESPACE" get statefulset keycloak >/dev/null 2>&1; then
    fail "the lite profile runs a StatefulSet keycloak: it carries no identity provider (ADR-013, question 1)"
  fi
  for secret in $E2E_IDP_SECRETS; do
    if kube_e2e --namespace "$E2E_APP_NAMESPACE" get secret "$secret" >/dev/null 2>&1; then
      fail "the lite profile holds the Secret $secret of the identity layer"
    fi
  done
  # Mailpit has no place in lite: no sender, so no server (ADR-014, condition 15).
  for object in deployment/mailpit service/mailpit networkpolicy/mailpit httproute/mail secret/mail-ui-auth; do
    if kube_e2e --namespace "$E2E_APP_NAMESPACE" get "$object" >/dev/null 2>&1; then
      fail "the lite profile left $object: it has no mail server (ADR-014, condition 15)"
    fi
  done
  mail_images="$(kube_e2e get pods --all-namespaces \
    --output 'jsonpath={range .items[*]}{range .spec.containers[*]}{.image}{"\n"}{end}{end}' 2>/dev/null | grep -c '/axllent/mailpit' || true)"
  [ "${mail_images:-0}" -eq 0 ] || fail "the lite profile runs $mail_images container(s) from the image of Mailpit"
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

# The identity layer (step 15; ADR-013, conditions 1, 3 and 6): Keycloak, one
# replica Ready, from quay.io by digest, with its two Secrets and its route. E29
# reads what it does; this part only says that the layer is there.
keycloak_ready="$(kube_e2e --namespace "$E2E_APP_NAMESPACE" get statefulset keycloak --output 'jsonpath={.status.readyReplicas}/{.spec.replicas}' 2>/dev/null)"
[ "$keycloak_ready" = 1/1 ] || fail "the StatefulSet keycloak of the standard profile is not ready (readyReplicas/replicas=\"$keycloak_ready\")"
keycloak_images="$(kube_e2e --namespace "$E2E_APP_NAMESPACE" get pod keycloak-0 --output 'jsonpath={range .spec.containers[*]}{.image}{"\n"}{end}' 2>/dev/null)"
case "$keycloak_images" in
  quay.io/keycloak/keycloak:*@sha256:*) ;;
  *) fail "the container of keycloak-0 runs \"$keycloak_images\", quay.io/keycloak/keycloak by tag and digest expected (ADR-013, condition 1)" ;;
esac
for secret in $E2E_IDP_SECRETS; do
  kube_e2e --namespace "$E2E_APP_NAMESPACE" get secret "$secret" >/dev/null 2>&1 || fail "the Secret $secret of the identity layer is missing in the standard profile"
done
kube_e2e --namespace "$E2E_APP_NAMESPACE" get httproute keycloak >/dev/null 2>&1 || fail "the HTTPRoute keycloak of the identity layer is missing in the standard profile"

# Mailpit is there too, from the layer of step 16 (ADR-014, conditions 1, 5 and
# 15); how it behaves is E31's.
available="$(kube_e2e --namespace "$E2E_APP_NAMESPACE" get deployment "$E2E_MAIL_DEPLOYMENT" --output 'jsonpath={.status.conditions[?(@.type=="Available")].status}' 2>/dev/null)"
[ "$available" = True ] || fail "the Deployment $E2E_MAIL_DEPLOYMENT is not available in the standard profile (ADR-014, condition 15)"
mail_image="$(kube_e2e --namespace "$E2E_APP_NAMESPACE" get pods --selector app.kubernetes.io/name=mailpit \
  --output 'jsonpath={range .items[*]}{range .spec.containers[*]}{.image}{"\n"}{end}{end}' 2>/dev/null | grep . || true)"
case "$mail_image" in
  docker.io/axllent/mailpit:v*@sha256:????????????????????????????????????????????????????????????????) ;;
  *) fail "the pod of Mailpit runs \"$mail_image\"; ADR-014 wants docker.io/axllent/mailpit by tag and digest (condition 1)" ;;
esac
kube_e2e --namespace "$E2E_APP_NAMESPACE" get secret "$E2E_MAIL_SECRET" >/dev/null 2>&1 ||
  fail "the Secret $E2E_MAIL_SECRET is missing in the standard profile (ADR-014, condition 6)"
service_type="$(kube_e2e --namespace "$E2E_APP_NAMESPACE" get service mailpit --output 'jsonpath={.spec.type}' 2>/dev/null)"
[ "$service_type" = ClusterIP ] || fail "the Service mailpit is of type '$service_type', ClusterIP expected (ADR-014, condition 5)"
kube_e2e --namespace "$E2E_APP_NAMESPACE" get httproute mail >/dev/null 2>&1 ||
  fail "the HTTPRoute mail is missing in the standard profile (ADR-014, condition 14)"

e2e_finish
