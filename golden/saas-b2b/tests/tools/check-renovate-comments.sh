#!/usr/bin/env bash
# Checks that Renovate finds each version pinned in a script: Task and
# conftest in tests/tools/install.sh, kind in
# local/scripts/lib/preflight-checks.sh (research RS-17). Every line that
# sets a <NAME>_VERSION variable holds its
# value in double quotes, right below the comment that the custom manager of
# renovate.json reads:
#   # renovate: datasource=github-releases depName=<owner>/<repo>
# Without that comment, Renovate skips the version without a word. Called by
# tests/static/s23-renovate.sh, and in CELIAN by
# scripts/renovate/check-renovate.sh. One awk program shared by both, so the
# two checks cannot drift apart.
#
# Names after the script are depNames that Renovate must follow in it (<owner>/<repo>):
# a missing one fails, so that dropping a pinned tool, Betterleaks for instance
# (ADR-017, condition 5), does not go unseen.
#
# Usage: tests/tools/check-renovate-comments.sh <script> [<owner>/<repo> ...]
set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "usage: tests/tools/check-renovate-comments.sh <script> [<owner>/<repo> ...]" >&2
  exit 1
fi
if [ ! -f "$1" ]; then
  echo "check-renovate-comments.sh: $1 is missing." >&2
  exit 1
fi

script="$1"
shift

awk -v required="$*" '
  /^# renovate: datasource=github-releases depName=/ {
    name = $0
    sub(/^# renovate: datasource=github-releases depName=/, "", name)
    followed[name] = 1
  }
  /^[A-Z0-9_]+_VERSION=/ {
    found++
    if (prev !~ /^# renovate: datasource=github-releases depName=[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/ ||
        $0 !~ /^[A-Z0-9_]+_VERSION="[^" ]+"$/) {
      printf "%s, line %d: %s\n", FILENAME, NR, $0
      bad++
    }
  }
  { prev = $0 }
  END {
    if (found == 0) {
      printf "%s: no line sets a <NAME>_VERSION variable, so Renovate updates nothing in it.\n", FILENAME
      exit 1
    }
    if (bad > 0) {
      print "Each <NAME>_VERSION=\"<version>\" line sits right below \"# renovate: datasource=github-releases depName=<owner>/<repo>\", or Renovate does not see it."
      exit 1
    }
    n = split(required, names, " ")
    for (i = 1; i <= n; i++) {
      if (!(names[i] in followed)) {
        printf "%s: Renovate does not follow %s: no \"# renovate: datasource=github-releases depName=%s\" comment.\n", FILENAME, names[i], names[i]
        missing++
      }
    }
    if (missing > 0) exit 1
  }
' "$script" >&2
