#!/usr/bin/env bash
# control: S09
# carries: FR-006, FR-012; ADR-010, condition 2; research RS-14
#
# Each overlay, and each composition of a target layer, renders the same with
# the Kustomize of each GitOps engine (ADR-010, condition 2; R-31). The two
# engines do not run the same Kustomize, and a divergence would show on one
# target only:
# - Flux 2.10.1: kustomize-controller v1.10.2 pins Kustomize v5.8.1 in its
#   go.mod ("Pin kustomize to v5.8.1", replace of sigs.k8s.io/kustomize/api by
#   v0.21.1), read on 2026-11-30. kubectl 1.36 and 1.37 embed the same v5.8.1
#   (go.mod of kubernetes v1.36.6; `kubectl version --client` on the machine
#   of 2026-11-30), so `kubectl kustomize` is the Kustomize of Flux, and the
#   script refuses a kubectl that embeds another one;
# - Config Sync 1.25.2: its hydration controller runs a kustomize binary,
#   KUSTOMIZE_VERSION v5.4.2-gke.11 of Makefile at the tag v1.25.2, a build
#   that Google publishes in a bucket (gs://config-management-release) and not
#   on GitHub. The stand-in is the upstream release v5.4.2, the base of that
#   build, installed by tests/tools/install.sh with its SHA-256. What the
#   "-gke.11" patches change is not published: the gap is listed in the
#   README (tasks.md, gap 303).
# The versions above are facts of two releases. When the vendored Flux or the
# version of Config Sync in gcp/modules/config-sync/main.tf moves, this control stops
# and says which pin to read again, so that nobody bumps an engine and keeps
# the old comparison.
#
# A missing tool, or one at another version, is a fact of the machine, not a
# defect of the project: the message then starts with "wrong tool: <tool>:
# expected <version>, found <what>", which `celian check` reads to answer
# code 2, the environment, and not 3.
set -uo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
CDPATH='' cd -- "$root" || exit 2

# Read on 2026-11-30 (see above). One line each: the release, and what it runs.
readonly FLUX_KUSTOMIZE_CONTROLLER="v1.10.2"
readonly FLUX_KUSTOMIZE="v5.8.1"
readonly CONFIG_SYNC_VERSION="1.25.2"
readonly CONFIG_SYNC_KUSTOMIZE="v5.4.2-gke.11"
readonly CONFIG_SYNC_STAND_IN="v5.4.2"

install_file="local/vendor/flux/install.yaml"
config_sync_file="gcp/modules/config-sync/main.tf"

if ! command -v kubectl >/dev/null 2>&1; then
  echo "wrong tool: kubectl: expected a kubectl that embeds Kustomize $FLUX_KUSTOMIZE, found none on the PATH: S09 renders with the Kustomize of Flux (kubectl kustomize)." >&2
  exit 1
fi
if ! command -v kustomize >/dev/null 2>&1; then
  echo "wrong tool: kustomize: expected $CONFIG_SYNC_STAND_IN, found none on the PATH: S09 renders with the stand-in of the Kustomize of Config Sync (tests/tools/install.sh <dir> kustomize)." >&2
  exit 1
fi

embedded="$(kubectl version --client 2>/dev/null | sed -n 's/^Kustomize Version: //p')"
if [ "$embedded" != "$FLUX_KUSTOMIZE" ]; then
  echo "wrong tool: kubectl: expected a kubectl that embeds Kustomize $FLUX_KUSTOMIZE, found one that embeds ${embedded:-unknown}. Flux runs $FLUX_KUSTOMIZE (kustomize-controller $FLUX_KUSTOMIZE_CONTROLLER, go.mod): S09 compares the Kustomize of Flux with the one of Config Sync, so use a kubectl that embeds $FLUX_KUSTOMIZE (scripts/ci/install-kind-kubectl.sh)." >&2
  exit 1
fi
stand_in="$(kustomize version 2>/dev/null | head -n 1)"
if [ "$stand_in" != "$CONFIG_SYNC_STAND_IN" ]; then
  echo "wrong tool: kustomize: expected $CONFIG_SYNC_STAND_IN, found ${stand_in:-unknown}. It stands in for the Kustomize of Config Sync $CONFIG_SYNC_VERSION ($CONFIG_SYNC_KUSTOMIZE of its Makefile, base of the build): tests/tools/install.sh <dir> kustomize." >&2
  exit 1
fi

# The pins above describe the vendored release: stop when it moves.
if [ ! -f "$install_file" ]; then
  echo "$install_file is missing: Flux is not vendored yet (spec 001, T143)." >&2
  exit 1
fi
controller="$(sed -n 's#^ *image: ghcr.io/fluxcd/kustomize-controller:\([^ ]*\)$#\1#p' "$install_file" | head -n 1)"
if [ "$controller" != "$FLUX_KUSTOMIZE_CONTROLLER" ]; then
  echo "$install_file runs kustomize-controller ${controller:-unknown}, and S09 was written for $FLUX_KUSTOMIZE_CONTROLLER: read the go.mod of the new tag (the replace of sigs.k8s.io/kustomize/api), then change FLUX_KUSTOMIZE_CONTROLLER and FLUX_KUSTOMIZE here." >&2
  exit 1
fi
if [ -f "$config_sync_file" ]; then
  version="$(sed -n 's/^ *version *= *"\([^"]*\)".*$/\1/p' "$config_sync_file" | head -n 1)"
  if [ "$version" != "$CONFIG_SYNC_VERSION" ]; then
    echo "$config_sync_file pins Config Sync ${version:-unknown}, and S09 was written for $CONFIG_SYNC_VERSION: read KUSTOMIZE_VERSION in its Makefile at the new tag, then change CONFIG_SYNC_VERSION, CONFIG_SYNC_KUSTOMIZE and CONFIG_SYNC_STAND_IN here." >&2
    exit 1
  fi
fi

work="$(mktemp -d)" || exit 2
trap 'rm -rf "${work:?}"' EXIT

# Every overlay of the common layer, and every composition that a target layer
# builds on top of one: what a GitOps engine is asked to render.
compositions=""
for dir in k8s/overlays/*/ local/k8s/lite/ local/k8s/standard/ gcp/k8s/prod/; do
  dir="${dir%/}"
  [ -f "$dir/kustomization.yaml" ] || continue
  compositions="$compositions $dir"
done
if [ -z "$compositions" ]; then
  echo "no overlay found under k8s/overlays/: nothing to render with the two Kustomize." >&2
  exit 1
fi

failed=0
count=0
for dir in $compositions; do
  count=$((count + 1))
  name="$(printf '%s' "$dir" | tr '/' '-')"
  if ! kubectl kustomize "$dir" >"$work/$name.flux" 2>"$work/$name.flux.err"; then
    echo "$dir does not render with the Kustomize of Flux ($FLUX_KUSTOMIZE):" >&2
    cat "$work/$name.flux.err" >&2
    failed=1
    continue
  fi
  if ! kustomize build "$dir" >"$work/$name.configsync" 2>"$work/$name.configsync.err"; then
    echo "$dir does not render with the Kustomize of Config Sync ($CONFIG_SYNC_STAND_IN):" >&2
    cat "$work/$name.configsync.err" >&2
    failed=1
    continue
  fi
  if ! cmp -s "$work/$name.flux" "$work/$name.configsync"; then
    echo "$dir renders differently with the Kustomize of Flux ($FLUX_KUSTOMIZE) and with the one of Config Sync ($CONFIG_SYNC_STAND_IN); first differences (ADR-010, condition 2):" >&2
    diff "$work/$name.flux" "$work/$name.configsync" | head -n 20 >&2
    failed=1
  fi
done

if [ "$failed" -ne 0 ]; then
  exit 1
fi
echo "$count render(s) identical with the Kustomize of Flux ($FLUX_KUSTOMIZE) and of Config Sync ($CONFIG_SYNC_STAND_IN stand-in):$compositions"
