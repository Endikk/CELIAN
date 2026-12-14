#!/usr/bin/env bash
# control: S22
# carries: FR-008; ADR-005, condition 1
#
# The vendored platform keeps the settings of ADR-005 (condition 1):
# local/policy/envoy_render.rego reads the three vendored files and the
# namespace file with the references of local/tasks/local.yml, the controller
# image and both charts of Envoy Gateway, by tag and digest. Every CRD of
# gateway.networking.k8s.io comes from standard-install.yaml, the charts are
# rendered with crds.* as ADR-005 says, every image of the controller render
# is the controller of local/tasks/local.yml, the render is of the chart that
# local.yml names, and it holds the 21 objects that envoy_render.rego freezes
# by kind, namespace and name, with no binding to cluster-admin and no verb
# *. The vendored render names the namespace of the application by the token
# celian-app-namespace: the check reads the render with the token
# replaced by the name in k8s/base/namespace.yaml, the render that
# platform.sh applies. The controller watches its namespace and the one of the application,
# k8s/base/namespace.yaml, and no other; no ClusterRole of the render
# grants a right on Secrets or pods (ADR-005, complement of 2026-11-25). The
# namespace of Envoy Gateway enforces Pod Security. A Renovate PR that moves
# the references without redoing the render fails here. Then
# local/scripts/platform.sh, against a simulated kubectl, refuses
# a controller image that is not the one of the render, before any kubectl
# call; task up passes it ENVOY_GATEWAY_IMAGE of local/tasks/local.yml.
set -uo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)"
CDPATH='' cd -- "$root" || exit 2
# shellcheck disable=SC1091 # sourced file, checked on its own
. tests/tools/need-tool.sh || exit 1

tasks_file="local/tasks/local.yml"
gateway_api="local/vendor/gateway-api/standard-install.yaml"
crds_render="local/vendor/envoy-gateway/gateway-crds-helm.yaml"
helm_render="local/vendor/envoy-gateway/gateway-helm.yaml"
namespace_file="local/platform/namespace.yaml"
app_namespace_file="k8s/base/namespace.yaml"
platform_script="local/scripts/platform.sh"
fake_kubectl="local/tests/preflight/fakes/kubectl"

need_tool conftest "run tests/tools/install.sh <dir>, then put <dir> on PATH."
for file in "$gateway_api" "$crds_render" "$helm_render" "$namespace_file" "$app_namespace_file"; do
  if [ ! -f "$file" ]; then
    echo "$file is missing: the platform of task up is not vendored yet (spec 001, T058)." >&2
    exit 1
  fi
done

# var NAME: the value of NAME under vars: of local/tasks/local.yml.
var() {
  awk -v key="$1:" '$1 == key { print $2; exit }' "$tasks_file"
}
controller="$(var ENVOY_GATEWAY_IMAGE)"
helm_chart="$(var ENVOY_GATEWAY_HELM_IMAGE)"
crds_chart="$(var ENVOY_GATEWAY_CRDS_HELM_IMAGE)"
# Each value is checked before it enters the data of the policy, so the
# JSON written below needs no escaping; the policy checks their shape.
for value in "$controller" "$helm_chart" "$crds_chart"; do
  if ! [[ $value =~ ^[A-Za-z0-9./:@_-]*$ ]]; then
    echo "$tasks_file: \"$value\" is not an image reference." >&2
    exit 1
  fi
done

work="$(mktemp -d)" || exit 2
trap 'rm -rf "${work:?}"' EXIT
printf '{"envoy_gateway":{"controller":"%s","helm_chart":"%s","crds_chart":"%s"}}\n' \
  "$controller" "$helm_chart" "$crds_chart" >"$work/references.json"

# The render holds the token where the namespace of the application
# goes: the policy reads the render that platform.sh applies, with the name of
# k8s/base/namespace.yaml in its place. A render without the token, or a name
# that is not a namespace name, stops here.
token="celian-app-namespace"
app_namespace="$(awk '$1 == "name:" { print $2; exit }' "$app_namespace_file")"
if ! [[ $app_namespace =~ ^[a-z0-9]([-a-z0-9]*[a-z0-9])?$ ]]; then
  echo "$app_namespace_file names \"$app_namespace\": a namespace name is expected." >&2
  exit 1
fi
if ! grep -q -F -e "$token" "$helm_render"; then
  echo "$helm_render holds no $token: the render of the controller names the namespace of the application by that token." >&2
  exit 1
fi
mkdir -p "$work/applied/local/vendor/envoy-gateway"
applied_render="$work/applied/$helm_render"
sed -e "s/$token/$app_namespace/g" "$helm_render" >"$applied_render"

conftest verify --no-color --policy local/policy --namespace envoy_render || exit 1
conftest test --no-color --combine --policy local/policy --namespace envoy_render \
  --data "$work/references.json" "$gateway_api" "$crds_render" "$applied_render" "$namespace_file" \
  "$app_namespace_file" || exit 1

if [ ! -f "$platform_script" ]; then
  echo "$platform_script is missing: it checks the render before it applies it (spec 001, T061)." >&2
  exit 1
fi
mkdir -p "$work/bin"
ln -s "$root/$fake_kubectl" "$work/bin/kubectl"
other="docker.io/envoyproxy/gateway:v1.9.4@sha256:0000000000000000000000000000000000000000000000000000000000000000"
status=0
out="$(HOME="$work" FAKE_LOG="$work/calls.log" PATH="$work/bin:$PATH" \
  bash "$platform_script" check "$other" 2>&1)" || status=$?
if [ "$status" -eq 0 ]; then
  echo "platform.sh check passed with $other, an image that the render does not run." >&2
  exit 1
fi
case "$out" in
  *"$other"*) ;;
  *)
    echo "platform.sh check refused another controller image without naming it: $out" >&2
    exit 1
    ;;
esac
if [ -s "$work/calls.log" ]; then
  echo "platform.sh check called kubectl: $(tr '\n' ';' <"$work/calls.log")" >&2
  exit 1
fi
echo "The vendored platform keeps the settings of ADR-005 and the release of local/tasks/local.yml."
