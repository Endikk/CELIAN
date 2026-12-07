#!/usr/bin/env bash
# Pre-commit hook: scans the staged changes with Betterleaks (principle IX).
# The hook of the configuration is `repo: local`, `language: system`: it runs
# the binary that tests/tools/install.sh installed after checking its sum and
# its signature, not a module that pre-commit would compile on the machine
# (ADR-017, conditions 4 and 5, question 1).
#
# Usage: tests/tools/betterleaks-hook.sh <exception list>
# The list is .betterleaks.toml, passed by --config: Betterleaks reads no
# configuration of the repository it scans on its own, and this script never
# turns that on (GHSA-93cv-92xc-php5).
#
# What it refuses, before the scanner runs (S37 runs this script against a
# fake betterleaks):
# - no betterleaks on the PATH: install it with tests/tools/install.sh <dir>
#   betterleaks, then put <dir> on the PATH;
# - a version below BETTERLEAKS_MIN_VERSION, which holds the fix of the
#   GHSA-93cv-92xc-php5 advisory, and any version 2 or prerelease: Betterleaks
#   2 changes the command line and the validation flags, and misses a secret
#   that 1.10.1 finds (ADR-017, conditions 3 and 9);
# - BETTERLEAKS_VALIDATE and BETTERLEAKS_ANALYZE set, to any value: they turn
#   on the online validation of Betterleaks 2, which sends the secret to its
#   provider during the commit (ADR-017, condition 3).
# It passes no validation flag either, and no flag that switches a rule off.
set -euo pipefail

BETTERLEAKS_MIN_VERSION="1.10.0"

die() {
  echo "betterleaks-hook.sh: $1" >&2
  exit 1
}

[ "$#" -eq 1 ] || die "usage: tests/tools/betterleaks-hook.sh <exception list>"
config="$1"
[ -f "$config" ] || die "$config is missing: it is the exception list that --config reads."

for name in BETTERLEAKS_VALIDATE BETTERLEAKS_ANALYZE; do
  if printenv "$name" >/dev/null 2>&1; then
    die "$name is set: online validation sends the secret to its provider, and is refused here (ADR-017, condition 3). Unset it."
  fi
done

# A missing betterleaks, or one outside the accepted range, is a fact of the
# machine: the message holds "wrong tool: betterleaks: expected <version>,
# found <what>", which `celian check` reads to answer code 2, the
# environment, and not 3.
command -v betterleaks >/dev/null 2>&1 ||
  die "wrong tool: betterleaks: expected 1.x.y from $BETTERLEAKS_MIN_VERSION on, found none on the PATH: run tests/tools/install.sh <dir> betterleaks, then put <dir> on the PATH."

version="$(betterleaks version 2>/dev/null | head -n 1 | tr -d '[:space:]')"
version="${version#v}"
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] ||
  die "cannot read the version of betterleaks (got '$version'): a release of the branch v1 is expected, 1.x.y."
if ! awk -v have="$version" -v want="$BETTERLEAKS_MIN_VERSION" 'BEGIN {
  split(have, h, "."); split(want, w, ".")
  if (h[1] + 0 != 1) exit 1
  for (i = 1; i <= 3; i++) {
    if (h[i] + 0 > w[i] + 0) exit 0
    if (h[i] + 0 < w[i] + 0) exit 1
  }
  exit 0
}'; then
  die "wrong tool: betterleaks: expected 1.x.y from $BETTERLEAKS_MIN_VERSION on, found $version (GHSA-93cv-92xc-php5; ADR-017, conditions 2 and 9)."
fi

exec betterleaks git --pre-commit --staged --redact --verbose --no-banner --config "$config"
