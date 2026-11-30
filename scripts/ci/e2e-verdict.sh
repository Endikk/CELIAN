#!/usr/bin/env bash
# The verdict of the job e2e-lite, the check that the ruleset of main requires.
# It stands for the parts of the tests on kind (job e2e-lite-part), which each
# get a context of their own that no ruleset names, and it runs even when a
# part fails or is skipped (if: always(), research RS-17).
#
# Usage: e2e-verdict.sh <result of changes> <code output of changes> <result of the parts>
# The results are those of the needs context: success, failure, cancelled or
# skipped. Exits 0 when the check passes, 1 otherwise, saying why:
# - the change check must have succeeded, or nothing says whether the parts
#   had to run;
# - code=true: every part must have succeeded, a skipped one is a failure;
# - code=false: documentation alone, the parts must have been skipped.
set -euo pipefail

[ "$#" -eq 3 ] || {
  echo "usage: e2e-verdict.sh <result of changes> <code output of changes> <result of the parts>" >&2
  exit 2
}
changes="$1"
code="$2"
parts="$3"

if [ "$changes" != success ]; then
  echo "e2e-lite: the job changes ended with '$changes': nothing says whether the tests had to run." >&2
  exit 1
fi

case "$code:$parts" in
  true:success)
    echo "e2e-lite: every part of the tests on kind passed."
    ;;
  false:skipped)
    echo "e2e-lite: documentation alone changed, the tests on kind were skipped."
    ;;
  true:*)
    echo "e2e-lite: code changed and the parts ended with '$parts', not success." >&2
    exit 1
    ;;
  false:*)
    echo "e2e-lite: documentation alone changed, yet the parts ended with '$parts': the change check and the parts disagree." >&2
    exit 1
    ;;
  *)
    echo "e2e-lite: the job changes gave code='$code', neither true nor false." >&2
    exit 1
    ;;
esac
