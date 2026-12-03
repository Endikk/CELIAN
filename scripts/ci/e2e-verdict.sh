#!/usr/bin/env bash
# The verdict of an aggregate job that the ruleset of main requires. e2e-lite
# and e2e-standard call it for their parts of the tests on kind (job
# e2e-lite-part, e2e-standard-part), which each get a context of their own that
# no ruleset names; scripts/ci/matrix-verdict.sh calls it for each part of the
# blueprint matrix. The aggregate runs even when a part fails or is skipped
# (if: always(), research RS-17). Every message starts with the name of the
# check given first, so that a failure of e2e-standard never reads as one of
# e2e-lite (spec 003, T013).
#
# Usage: e2e-verdict.sh <check> <result of changes> <code output of changes> <result of the parts>
# The results are those of the needs context: success, failure, cancelled or
# skipped. Exits 0 when the check passes, 1 otherwise, saying why, and 2 on a
# wrong call:
# - the change check must have succeeded, or nothing says whether the parts
#   had to run;
# - code=true: every part must have succeeded, a skipped one is a failure;
# - code=false: documentation alone, the parts must have been skipped.
set -euo pipefail

usage() {
  echo "usage: e2e-verdict.sh <check> <result of changes> <code output of changes> <result of the parts>" >&2
  exit 2
}

[ "$#" -eq 4 ] || usage
check="$1"
changes="$2"
code="$3"
parts="$4"
[[ $check =~ ^[a-z0-9]+(-[a-z0-9]+)*$ ]] || usage

if [ "$changes" != success ]; then
  echo "$check: the job changes ended with '$changes': nothing says whether the parts had to run." >&2
  exit 1
fi

case "$code:$parts" in
  true:success)
    echo "$check: every part passed."
    ;;
  false:skipped)
    echo "$check: documentation alone changed, the parts were skipped."
    ;;
  true:*)
    echo "$check: code changed and the parts ended with '$parts', not success." >&2
    exit 1
    ;;
  false:*)
    echo "$check: documentation alone changed, yet the parts ended with '$parts': the change check and the parts disagree." >&2
    exit 1
    ;;
  *)
    echo "$check: the job changes gave code='$code', neither true nor false." >&2
    exit 1
    ;;
esac
