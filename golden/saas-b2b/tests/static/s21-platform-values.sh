#!/usr/bin/env bash
# control: S21
# carries: FR-010, FR-017; ADR-004, version rule; ADR-012, condition 5; ADR-015, condition 16
#
# The Kubernetes minor, the Postgres major and the line of the cache engine
# have one value each, in platform.yaml, and every file that repeats them
# agrees with it. Runs the tests of policy package platform_values, then the
# policy on the real files.
# Step 1 gave it platform.yaml alone; step 6 (T041) adds the kind
# configuration; T065 and T105 add the Postgres manifests and the OpenTofu
# layer to "inputs"; step 19 adds the images of the cache layer (ADR-015,
# condition 16). The OpenTofu files join when the gcp layer is there: a
# project rendered for the local target alone has no gcp/ folder.
set -euo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
CDPATH='' cd -- "$root"
# shellcheck disable=SC1091 # sourced file, checked on its own
. tests/tools/need-tool.sh || exit 1

inputs="platform.yaml local/kind/cluster.yaml local/data/statefulset.yaml"
inputs="$inputs local/data/cache/deployment.yaml local/data/cache/probe/job.yaml"

if [ -d gcp ]; then
  set -- gcp/envs/prod/*.tf gcp/modules/*/*.tf
  if [ ! -f "$1" ]; then
    echo "gcp/ holds no OpenTofu file in gcp/envs/prod/: S21 cannot compare the gcp layer with platform.yaml." >&2
    exit 1
  fi
  inputs="$inputs $*"
fi

need_tool conftest "run tests/tools/install.sh <dir>, then put <dir> on PATH."

for file in $inputs; do
  if [ ! -f "$file" ]; then
    echo "$file is missing: it holds the values shared by both layers (data-model, \"Valeurs partagées\")." >&2
    exit 1
  fi
done

conftest verify --no-color --policy policy --namespace platform_values
# shellcheck disable=SC2086 # $inputs is a list of paths without spaces
conftest test --no-color --combine --policy policy --namespace platform_values $inputs
