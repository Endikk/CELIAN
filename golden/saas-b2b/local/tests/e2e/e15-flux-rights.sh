#!/usr/bin/env bash
# control: E15
# carries: FR-006, FR-012; ADR-010, condition 3; research RS-14
#
# The rights of the binding of Flux, standard profile (spec 001, T142). The
# binding is suspended and delivers no source, so Flux writes nothing and
# the test cannot watch it write (research RS-14). It asks the API of the
# cluster instead, with `kubectl auth can-i --as system:serviceaccount:<ns>:<name>`
# (Kubernetes documentation, "Authorization overview", "Checking API access",
# read on 2026-11-30), for the service account that each Kustomization of
# flux-system names:
# - it can write the objects that the composition holds in the namespace of
#   its environment (a positive control, so that the refusals below prove
#   something), and patch the namespace of its environment by name;
# - it can write nothing in another namespace: kube-system, flux-system,
#   envoy-gateway-system, and a namespace that the test creates, standing for
#   the namespace of another environment, which removes it afterwards;
# - it can create or delete no namespace, patch no other one, and write no
#   cluster-wide object (CRDs, ClusterRoles, ClusterRoleBindings, nodes);
# - it reads no Secret anywhere, and holds no right in the namespace of the
#   application on Secrets either.
# The test never wakes the binding: every Kustomization is suspended before
# and after, and the test fails if one was not.
# On the lite profile there is no Flux, and the test says so and passes.
set -uo pipefail
# shellcheck disable=SC1091 # lib/e2e.sh is checked on its own
. "$(dirname -- "${BASH_SOURCE[0]}")/lib/e2e.sh"

readonly FLUX_NAMESPACE="flux-system"
readonly FOREIGN_NAMESPACE="e2e-e15-other-environment"

foreign_created=no
cleanup() {
  if [ "$foreign_created" = yes ]; then
    remove_client_namespace "$FOREIGN_NAMESPACE"
  fi
}
trap cleanup EXIT

must_succeed up || e2e_finish

if ! printf '%s\n' "$OUTPUT" | grep -q '^Profile: standard'; then
  printf 'note: the lite profile carries no Flux, nothing to check.\n'
  e2e_finish
  # e2e_finish returns when nothing failed: stop here, the checks below need Flux.
  exit 0
fi

# can_i ACCOUNT VERB RESOURCE [NAMESPACE] [NAME]: prints yes or no. A call that
# fails to ask (the API did not answer) prints "error", never "no".
can_i() {
  local account="$1" verb="$2" resource="$3" namespace="${4:-}" name="${5:-}" args answer
  args=(auth can-i "$verb" "$resource${name:+/$name}" --as "system:serviceaccount:$account")
  if [ -n "$namespace" ]; then
    args+=(--namespace "$namespace")
  fi
  answer="$(kube_e2e "${args[@]}" 2>/dev/null)" || :
  case "$answer" in
    yes | no) printf '%s' "$answer" ;;
    *) printf 'error' ;;
  esac
}

expect_no() {
  local answer
  answer="$(can_i "$@")"
  [ "$answer" = no ] || fail "$1 may ${*:2} (answer: $answer), and the binding of an environment writes nothing outside its namespace (ADR-010, condition 3)"
}

expect_yes() {
  local answer
  answer="$(can_i "$@")"
  [ "$answer" = yes ] || fail "$1 may not ${*:2} (answer: $answer): the positive control fails, so the refusals prove nothing"
}

bindings="$(kube_e2e --namespace "$FLUX_NAMESPACE" get kustomizations.kustomize.toolkit.fluxcd.io \
  --output 'jsonpath={range .items[*]}{.metadata.namespace}{"|"}{.metadata.name}{"|"}{.spec.serviceAccountName}{"|"}{.spec.suspend}{"\n"}{end}' 2>/dev/null | grep . || true)"
if [ -z "$bindings" ]; then
  fail "no Kustomization in $FLUX_NAMESPACE: the binding of the environment is missing (research RS-14)"
  e2e_finish
fi

if kube_e2e create namespace "$FOREIGN_NAMESPACE" >/dev/null 2>&1; then
  foreign_created=yes
else
  fail "could not create the namespace $FOREIGN_NAMESPACE, which stands for another environment"
fi

checked=0
while IFS='|' read -r namespace name account suspended; do
  [ -n "$name" ] || continue
  if [ "$suspended" != true ]; then
    fail "the Kustomization $namespace/$name is not suspended before the test: the test never wakes it, and S28 expects it suspended"
  fi
  if [ -z "$account" ]; then
    fail "the Kustomization $namespace/$name names no service account"
    continue
  fi
  subject="$namespace:$account"
  checked=$((checked + 1))
  if ! kube_e2e --namespace "$namespace" get serviceaccount "$account" >/dev/null 2>&1; then
    fail "the Kustomization $namespace/$name names the service account $account, which does not exist"
    continue
  fi

  # Positive control: its own environment.
  expect_yes "$subject" patch deployments.apps "$E2E_APP_NAMESPACE"
  expect_yes "$subject" create statefulsets.apps "$E2E_APP_NAMESPACE"
  expect_yes "$subject" delete services "$E2E_APP_NAMESPACE"
  expect_yes "$subject" patch namespaces "" "$E2E_APP_NAMESPACE"

  # Nothing in another environment, nor in the namespaces of the platform.
  for other in kube-system "$FLUX_NAMESPACE" envoy-gateway-system "$FOREIGN_NAMESPACE" default; do
    for resource in deployments.apps statefulsets.apps services configmaps networkpolicies.networking.k8s.io \
      gateways.gateway.networking.k8s.io httproutes.gateway.networking.k8s.io serviceaccounts roles.rbac.authorization.k8s.io \
      rolebindings.rbac.authorization.k8s.io; do
      for verb in create patch delete; do
        expect_no "$subject" "$verb" "$resource" "$other"
      done
    done
    expect_no "$subject" get secrets "$other"
  done

  # Nothing cluster-wide, and no namespace but its own.
  expect_no "$subject" create namespaces
  expect_no "$subject" delete namespaces "" "$E2E_APP_NAMESPACE"
  for other in kube-system "$FLUX_NAMESPACE" "$FOREIGN_NAMESPACE"; do
    expect_no "$subject" patch namespaces "" "$other"
  done
  for resource in customresourcedefinitions.apiextensions.k8s.io clusterroles.rbac.authorization.k8s.io \
    clusterrolebindings.rbac.authorization.k8s.io nodes persistentvolumes; do
    for verb in create patch delete; do
      expect_no "$subject" "$verb" "$resource"
    done
  done
  expect_no "$subject" get secrets
  expect_no "$subject" list secrets
  expect_no "$subject" get secrets "$E2E_APP_NAMESPACE"
done <<<"$bindings"

[ "$checked" -gt 0 ] || fail "no binding with a service account was checked"

# Still asleep afterwards.
awake="$(kube_e2e --namespace "$FLUX_NAMESPACE" get kustomizations.kustomize.toolkit.fluxcd.io \
  --output 'jsonpath={range .items[*]}{.metadata.name}={.spec.suspend}{"\n"}{end}' 2>/dev/null | grep -v '=true$' | grep . || true)"
[ -z "$awake" ] || fail "a Kustomization is not suspended after the test: $(printf '%s' "$awake" | tr '\n' ' ')"

printf 'note: %s binding(s) checked against the API, none woken.\n' "$checked"
e2e_finish
