#!/usr/bin/env bash
# control: S33
# carries: FR-004, FR-006, FR-016; ADR-007, condition 1; ADR-011, condition 10; ADR-013, conditions 1 to 9, 11, 14 to 16
#
# The identity layer of the local layer, Keycloak in the standard profile
# (step 15), as ADR-013 wants it. local/identity is rendered with the Kustomize
# of kubectl, as task up applies it, so that the realm is read from its
# ConfigMap as the cluster gets it; local/policy/identity_layer.rego reads the
# render and the setup Job of task up (local/identity/setup/job.yaml), then:
# - the ports of the settings that name the gateway (the hostname of Keycloak,
#   the redirect URIs and the origins of the client of the front) are the host
#   ports of local/tasks/local.yml;
# - the registry of the image of Keycloak is in local/mirror/registries, the
#   list from which the mirror and the nodes derive (ADR-011, condition 10);
# - the script of the database, local/identity/database.sh, makes a role without
#   superuser, creation of databases or creation of roles, owner of a database
#   of its own that nobody else may open (ADR-013, conditions 9 and 15);
# - no file of the common layer, of the gcp layer or of the API names Keycloak
#   (conditions 14 and 16; S06 reads the render of the common layer too).
set -uo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)"
CDPATH='' cd -- "$root" || exit 2
# shellcheck disable=SC1091 # sourced file, checked on its own
. tests/tools/need-tool.sh || exit 1

layer="local/identity"
setup="$layer/setup/job.yaml"
script="local/identity/database.sh"
tasks="local/tasks/local.yml"
registries="local/mirror/registries"

for tool in conftest kubectl; do
  need_tool "$tool" "S33 renders the identity layer with kubectl kustomize and reads it with conftest."
done
for file in "$layer/kustomization.yaml" "$setup" "$script"; do
  if [ ! -f "$file" ]; then
    echo "$file is missing: the identity layer of ADR-013 is not written yet (spec 001, T149)." >&2
    exit 1
  fi
done

work="$(mktemp -d)" || exit 2
trap 'rm -rf "${work:?}"' EXIT
if ! kubectl kustomize "$layer" >"$work/identity.yaml" 2>"$work/identity.err"; then
  echo "kubectl kustomize $layer failed:" >&2
  cat "$work/identity.err" >&2
  exit 1
fi

conftest verify --no-color --policy local/policy --namespace identity_layer || exit 1
conftest test --no-color --combine --policy local/policy --namespace identity_layer "$work/identity.yaml" "$setup" || exit 1

status=0

# The host ports: HTTP and HTTPS, as the Taskfile of the local layer sets them.
http_port="$(awk '$1 == "GATEWAY_HTTP_PORT:" { gsub(/"/, "", $2); print $2; exit }' "$tasks")"
https_port="$(awk '$1 == "GATEWAY_HTTPS_PORT:" { gsub(/"/, "", $2); print $2; exit }' "$tasks")"
if [ -z "$http_port" ] || [ -z "$https_port" ]; then
  echo "$tasks gives no GATEWAY_HTTP_PORT or GATEWAY_HTTPS_PORT: S33 cannot compare the ports of the identity layer (ADR-013, condition 4)." >&2
  exit 1
fi
hostname_url="$(awk '$1 == "-" && $2 == "name:" { name = $3 } $1 == "value:" && name == "KC_HOSTNAME" { gsub(/"/, "", $2); print $2; exit }' "$layer/statefulset.yaml")"
if [ "$hostname_url" != "http://localhost:$http_port" ]; then
  echo "KC_HOSTNAME is \"$hostname_url\" in $layer/statefulset.yaml, \"http://localhost:$http_port\" expected: the host port of the gateway is GATEWAY_HTTP_PORT of $tasks (ADR-013, condition 4)." >&2
  status=1
fi
realm_file="$(find "$layer" -type f -name '*.json' | LC_ALL=C sort | head -n 1)"
if [ -z "$realm_file" ]; then
  echo "$layer holds no realm file (*.json): the realm of the application is imported at the start (ADR-013, section on the layers)." >&2
  exit 1
fi
for expected in "http://localhost:$http_port/" "https://localhost:$https_port/" "http://localhost:$http_port" "https://localhost:$https_port"; do
  if ! grep -q -F "\"$expected\"" "$realm_file"; then
    echo "$realm_file does not list \"$expected\" among the redirect URIs and the origins of the client of the front: the host ports are those of $tasks." >&2
    status=1
  fi
done

# The registry of the image, in the list that the mirror derives from.
registry="$(awk '/image:/ { for (i = 1; i <= NF; i++) if ($i ~ /^quay\.io\//) { sub(/\/.*/, "", $i); print $i; exit } }' "$layer/statefulset.yaml")"
if [ "$registry" != "quay.io" ]; then
  echo "$layer/statefulset.yaml names no image of quay.io: ADR-013 retains quay.io/keycloak/keycloak." >&2
  status=1
elif ! awk -v want="$registry" '$1 == want { found = 1 } END { exit !found }' "$registries"; then
  echo "$registries lists no $registry: the node pulls the image of Keycloak through the mirror, from the one list of registries (ADR-011, condition 10; ADR-013, conditions 1 and 12)." >&2
  status=1
fi

# The database script: the role is not a superuser, makes no database and no
# role, owns a database of its own, and nobody else may connect to it.
for needle in 'CREATE ROLE keycloak' 'NOSUPERUSER' 'NOCREATEDB' 'NOCREATEROLE' 'OWNER keycloak' 'REVOKE CONNECT ON DATABASE keycloak FROM PUBLIC'; do
  if ! grep -q -F "$needle" "$script"; then
    echo "$script does not contain \"$needle\": the role and the database of Keycloak are made as ADR-013, conditions 9 and 15 want." >&2
    status=1
  fi
done
if grep -q -E '(^|[^O])SUPERUSER' "$script"; then
  echo "$script writes SUPERUSER without NO before it: the role of Keycloak is not a superuser (ADR-013, condition 9)." >&2
  status=1
fi

# No name of Keycloak outside the local layer (conditions 14 and 16): the
# manifests of the common layer, the layer gcp, the code of the API and of the
# front. The documents and the tests of the layer are not manifests.
strays="$(grep -r -l -i -E 'keycloak|quay\.io' k8s gcp src --include='*.yaml' --include='*.yml' --include='*.tf' --include='*.cs' --include='*.ts' --include='*.tsx' --include='*.json' 2>/dev/null | grep -v '/node_modules/' | grep -v '/obj/' | grep -v '/bin/' | grep -v 'package-lock.json' || true)"
if [ -n "$strays" ]; then
  echo "Keycloak or quay.io is named outside the local layer, in: $(printf '%s' "$strays" | tr '\n' ' ') (ADR-013, conditions 14 and 16)." >&2
  status=1
fi

if [ "$status" -eq 0 ]; then
  echo "The identity layer is Keycloak as ADR-013 wants it: image by digest, restricted pod, ports and routes closed, credentials by Secret, realm without secret."
fi
exit "$status"
