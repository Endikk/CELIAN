#!/usr/bin/env bash
# control: AU31
# carries: FR-009, FR-010; ADR-019, conditions 4, 7 and 8
#
# The API checks every token except where the lite profile of the local target
# has no identity provider (spec 001, T174). Rendered with the Kustomize of
# kubectl, as task up applies it:
# - the lite composition, local/k8s/lite, sets AUTH_MODE to Disabled, and is the
#   only place of the repository that does;
# - the standard composition, local/k8s/standard, sets Enforce;
# - the common layer (k8s/) and the gcp layer name no Disabled mode, and set no
#   AUTH_KEYS_ALLOW_HTTP: the setting that admits an HTTP address of keys is the
#   local layer's alone (S31 holds the gcp side on the render of gcp/k8s/prod).
# The rules are run on fabricated renders too, which they must refuse.
set -euo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)"
CDPATH='' cd -- "$root"
# shellcheck disable=SC1091 # sourced file, checked on its own
. tests/tools/need-tool.sh || exit 1

need_tool kubectl "AU31 renders the compositions with its Kustomize (tests/tools/install.sh, scripts/ci/install-kind-kubectl.sh)."

# value_of <render> <key>: the value of a key of the ConfigMap app-config in the render.
value_of() {
  # A document is a ConfigMap named app-config; its data lines are indented by two spaces.
  printf '%s\n' "$1" | awk -v key="$2" '
    /^---$/ { in_config = 0; is_map = 0; named = 0; held = ""; next }
    /^kind: ConfigMap$/ { is_map = 1 }
    /^  name: app-config$/ { named = 1 }
    index($0, "  " key ":") == 1 { held = substr($0, length(key) + 5); gsub(/"/, "", held) }
    is_map && named && held != "" && !done { print held; done = 1 }
    END { if (!done && is_map && named && held != "") print held }'
}

# check_renders <lite render> <standard render>: one line per breach.
check_renders() {
  local lite_mode standard_mode
  lite_mode="$(value_of "$1" AUTH_MODE)"
  standard_mode="$(value_of "$2" AUTH_MODE)"
  [ "$lite_mode" = "Disabled" ] || echo "AU31: the lite composition sets AUTH_MODE to \"$lite_mode\", Disabled expected: the lite profile has no identity provider (ADR-019)."
  [ "$standard_mode" = "Enforce" ] || echo "AU31: the standard composition sets AUTH_MODE to \"$standard_mode\", Enforce expected (ADR-019, condition 7)."
  [ "$(value_of "$2" AUTH_KEYS_ALLOW_HTTP)" = "true" ] || echo "AU31: the standard composition does not set AUTH_KEYS_ALLOW_HTTP to true: Keycloak speaks HTTP inside the cluster."
}

# check_files: one line per file outside the local layer that sets a Disabled mode or the HTTP setting.
check_files() {
  local file
  while IFS= read -r file; do
    [ -n "$file" ] || continue
    echo "AU31: $file names AUTH_MODE Disabled or AUTH_KEYS_ALLOW_HTTP: only the local layer may (ADR-019, condition 7)."
  done < <(grep -r -l -E -e '^[^#]*(AUTH_MODE:[[:space:]]*"?Disabled|AUTH_KEYS_ALLOW_HTTP)' k8s gcp/k8s gcp/envs gcp/modules 2>/dev/null || true)
  while IFS= read -r file; do
    [ -n "$file" ] || continue
    [ "$file" = "local/k8s/component/app-config.yaml" ] ||
      echo "AU31: $file sets AUTH_MODE Disabled: the one file that does is local/k8s/component/app-config.yaml, the lite default."
  done < <(grep -r -l -E -e '^[^#]*AUTH_MODE:[[:space:]]*"?Disabled' local --include='*.yaml' --include='*.yml' 2>/dev/null || true)
}

lite="$(kubectl kustomize local/k8s/lite)"
standard="$(kubectl kustomize local/k8s/standard)"
found="$(check_renders "$lite" "$standard"; check_files)"
if [ -n "$found" ]; then
  printf '%s\n' "$found" >&2
  exit 1
fi

# Fabricated renders: each breach is refused, the right pair is accepted.
cm() { printf 'apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: app-config\ndata:\n  AUTH_MODE: %s\n  AUTH_KEYS_ALLOW_HTTP: "true"\n' "$1"; }
failures=0
expect_breach() {
  [ -n "$(check_renders "$2" "$3")" ] || { failures=$((failures + 1)); printf 'AU31 case %s: no breach found, one expected.\n' "$1" >&2; }
}
[ -z "$(check_renders "$(cm Disabled)" "$(cm Enforce)")" ] || { failures=$((failures + 1)); echo "AU31 case right-pair: refused, it should pass." >&2; }
expect_breach standard-disabled "$(cm Disabled)" "$(cm Disabled)"
expect_breach lite-enforce "$(cm Enforce)" "$(cm Enforce)"
expect_breach standard-missing "$(cm Disabled)" "$(printf 'kind: ConfigMap\ndata:\n  X: y\n')"
expect_breach lite-lowercase "$(cm disabled)" "$(cm Enforce)"
expect_breach standard-without-http "$(cm Disabled)" "$(printf 'kind: ConfigMap\ndata:\n  AUTH_MODE: Enforce\n')"
if [ "$failures" -gt 0 ]; then
  printf '%s AU31 case(s) failed.\n' "$failures" >&2
  exit 1
fi
echo "AU31: Disabled only in the lite render of the local target, Enforce in the standard render, and 6 fabricated cases behave."
