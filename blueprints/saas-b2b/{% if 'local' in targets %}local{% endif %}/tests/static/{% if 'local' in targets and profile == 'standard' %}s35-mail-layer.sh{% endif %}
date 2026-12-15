#!/usr/bin/env bash
# control: S35
# carries: FR-004, FR-006; ADR-006, condition 2; ADR-014, conditions 1, 3 to 6, 10 and 13 to 15
#
# The mail layer of the local target keeps the conditions of ADR-014, once
# rendered: local/policy/mail_layer.rego reads the render of local/mail with
# the Kustomize of kubectl, as the standard composition applies it. The
# image, the pod security, the settings that send nothing out, the Service
# and the NetworkPolicy, the credential by secretKeyRef, the requests and the
# limits, the prefix /mail. Then, outside the render:
# - condition 13: nothing of Mailpit on the gcp target: no file of gcp/envs/, gcp/modules/
#   or gcp/k8s/ names Mailpit or the relay method CUSTOM_SMTP of Identity
#   Platform, and the README lists the gap;
# - condition 15: the lite composition renders no object of Mailpit, and the
#   standard composition renders the four of them (Deployment, Service,
#   NetworkPolicy and HTTPRoute), so that task up applies the layer there;
# The two compositions and the README are read as the repository has them.
set -uo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)"
CDPATH='' cd -- "$root" || exit 2
# shellcheck disable=SC1091 # sourced file, checked on its own
. tests/tools/need-tool.sh || exit 1

layer="local/mail"
lite="local/k8s/lite"
standard="local/k8s/standard"
readme="docs/blueprint.md"
# The line of the gap, as the catalog writes it for the absent target
# (ADR-014, "Entrée au catalogue"): the README carries it as it stands.
gap_line="Aucun serveur de mails de test sur GCP"

for tool in conftest kubectl; do
  need_tool "$tool" "S35 renders the mail layer with kubectl kustomize and reads it with conftest."
done
for file in "$layer/kustomization.yaml" "$lite/kustomization.yaml" "$standard/kustomization.yaml" "$readme"; do
  if [ ! -f "$file" ]; then
    echo "$file is missing: the mail layer of ADR-014 is not written yet (spec 001, T152)." >&2
    exit 1
  fi
done

work="$(mktemp -d)" || exit 2
trap 'rm -rf "${work:?}"' EXIT
if ! kubectl kustomize "$layer" >"$work/mail.yaml" 2>"$work/mail.err"; then
  echo "kubectl kustomize $layer failed:" >&2
  cat "$work/mail.err" >&2
  exit 1
fi
if ! kubectl kustomize "$lite" >"$work/lite.yaml" 2>"$work/lite.err"; then
  echo "kubectl kustomize $lite failed:" >&2
  cat "$work/lite.err" >&2
  exit 1
fi

if ! kubectl kustomize "$standard" >"$work/standard.yaml" 2>"$work/standard.err"; then
  echo "kubectl kustomize $standard failed:" >&2
  cat "$work/standard.err" >&2
  exit 1
fi

conftest verify --no-color --policy local/policy --namespace mail_layer || exit 1
conftest test --no-color --combine --policy local/policy --namespace mail_layer "$work/mail.yaml" || exit 1

# Condition 15: no Mailpit in the lite render, by name, by image or by port.
if grep -q -i -e mailpit -e axllent "$work/lite.yaml"; then
  echo "S35 (ADR-014, condition 15): the render of $lite names Mailpit; the lite profile has no sender, so no server." >&2
  exit 1
fi

# Condition 15, the other side: the standard render holds the four objects of
# the layer, each by kind and name. kubectl writes a kind before the metadata
# of its object, so the last kind read is the kind of the next name.
for want in "Deployment mailpit" "Service mailpit" "NetworkPolicy mailpit" "HTTPRoute mail"; do
  found="$(awk -v want="$want" '
    $1 == "kind:" { kind = $2 }
    $1 == "name:" && $0 ~ /^  name:/ && (kind " " $2) == want { print; exit }
  ' "$work/standard.yaml")"
  if [ -z "$found" ]; then
    echo "S35 (ADR-014, condition 15): the render of $standard holds no $want; the standard profile runs Mailpit, so task up must apply local/mail there." >&2
    exit 1
  fi
done

# Condition 13: nothing of Mailpit on the gcp target.
gcp_dirs=""
for dir in gcp/envs gcp/modules gcp/k8s; do
  [ -d "$dir" ] && gcp_dirs="$gcp_dirs $dir"
done
if [ -n "$gcp_dirs" ]; then
  # shellcheck disable=SC2086 # the folders split into words on purpose
  found="$(grep -r -I -n -i -e mailpit -e axllent -e CUSTOM_SMTP $gcp_dirs 2>/dev/null || true)"
  if [ -n "$found" ]; then
    echo "S35 (ADR-014, condition 13): the gcp target holds nothing of Mailpit and no CUSTOM_SMTP relay; Identity Platform keeps its method DEFAULT:" >&2
    printf '%s\n' "$found" >&2
    exit 1
  fi
fi
# The gap of the gcp target is listed where there is a gcp target.
if [ -d gcp ] && ! grep -q -F -e "$gap_line" "$readme"; then
  echo "S35 (ADR-014, condition 13): $readme does not list the gap of the gcp target, the line \"$gap_line\"." >&2
  exit 1
fi

echo "The mail layer keeps the conditions of ADR-014; nothing of Mailpit in the lite render or on the gcp target."
