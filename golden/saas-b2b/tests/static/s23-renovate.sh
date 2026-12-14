#!/usr/bin/env bash
# control: S23
# carries: FR-013; constitution, principle VI; ADR-004, version rule, point 5; ADR-005, updates, point 2; ADR-012, condition 5; ADR-016, condition 1
#
# The Renovate configuration of the generated project keeps its update
# rules: 7 days, the security exception, the approval on the Dependency
# Dashboard for the registries that Renovate cannot date (ADR-016), no other
# major for postgres, kind and its node image together, the charts and the
# controller of Envoy Gateway together. Runs the tests of policy packages renovate_delay (the
# delay, which holds for every renovate.json of CELIAN) and renovate_rules
# (the rules that follow platform.yaml, which holds the majors and minors
# they must follow), then both packages on renovate.json and platform.yaml.
# Last, the "# renovate:" comments of the workflows are checked (tests/tools/
# check-renovate-workflow-comments.sh), and the versions of tests/tools/install.sh and of
# local/scripts/lib/preflight-checks.sh keep the comments that let
# Renovate find them (tests/tools/check-renovate-comments.sh).
# Renovate never reads this file in CELIAN (research RS-17); the validator
# of Renovate reads it in X01.
set -euo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
CDPATH='' cd -- "$root"
# shellcheck disable=SC1091 # sourced file, checked on its own
. tests/tools/need-tool.sh || exit 1

inputs="renovate.json platform.yaml"
packages="renovate_delay renovate_rules"

need_tool conftest "run tests/tools/install.sh <dir>, then put <dir> on PATH."

for file in $inputs; do
  if [ ! -f "$file" ]; then
    echo "$file is missing: S23 reads the update rules of the generated project in renovate.json, and the values they follow in platform.yaml." >&2
    exit 1
  fi
done

# One package per run. conftest says nothing about a package it does not
# find (research RS-18); tests/run-static.sh refuses a policy that no
# control script names, so a misspelt name here fails there.
for package in $packages; do
  conftest verify --no-color --policy policy --namespace "$package"
  # shellcheck disable=SC2086 # $inputs is a list of paths without spaces
  conftest test --no-color --combine --policy policy --namespace "$package" $inputs
done

# The versions of tests/tools/install.sh and of
# local/scripts/lib/preflight-checks.sh (kind), each under the comment that the
# custom manager of renovate.json reads (package renovate_rules checks the
# manager itself).
# Betterleaks and cosign are followed too: dropping either would leave the scanner
# or the check of its signature on a version that nothing updates (ADR-017, condition 5).
bash tests/tools/check-renovate-comments.sh tests/tools/install.sh betterleaks/betterleaks sigstore/cosign
bash tests/tools/check-renovate-comments.sh local/scripts/lib/preflight-checks.sh

# The "# renovate:" comments of the workflows, which the preset
# customManagers:githubActionsVersions reads and this control does not see:
# no packageName, lookupName, registryUrl, extractVersion or versioning, and
# only the datasources in use. The failing cases are in tests/static/s23-cases/.
bash tests/tools/check-renovate-workflow-comments.sh .github/workflows/*.yml
bash tests/tools/check-renovate-workflow-comments.sh --cases tests/static/s23-cases
