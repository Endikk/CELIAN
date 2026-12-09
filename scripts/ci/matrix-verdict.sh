#!/usr/bin/env bash
# The verdict of the job blueprint-matrix, the check that the ruleset of main
# requires for the blueprint matrix (spec 003, T013; FR-006, FR-015; D24,
# contracts/matrix-verdict.md). It stands for every part of
# .github/workflows/blueprint-matrix.yml, one job per kind of part with a
# matrix of combinations since lot 6, and names each kind of part
# that did not pass, with its result.
#
# Usage: matrix-verdict.sh <event> <result of changes> <code output of changes> <part>=<result>...
# The event is the github.event_name of the run: pull_request, schedule or
# workflow_dispatch, any other is a wrong call. A part is the name of its job,
# such as "matrix-static"; its result is the one of the needs context
# (success, failure, cancelled or skipped), empty when the job is missing from
# needs. On a pull request, a part of the night, one with no job in
# `matrix-jobs.sh --expected pull_request` (decision of 2026-12-09), must have
# been skipped. Every other part is judged by the rule of
# scripts/ci/e2e-verdict.sh: with code=true it must have succeeded, with
# code=false (documentation alone, on a pull request) it must have been
# skipped. At night and on demand, code is always true, so every part must
# have succeeded. needs merges the entries of a matrix in one result, in a way
# GitHub does not document (S45-1): scripts/ci/matrix-jobs.sh then judges each
# entry, when code=true.
#
# Exits 0 when every part passed, or when documentation alone changed and every
# part was skipped; 1 otherwise, with one line "blueprint-matrix: <part>:
# <result>" per part that did not pass; 2 on a wrong call.
set -euo pipefail

readonly CHECK="blueprint-matrix"
here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
rule="$here/e2e-verdict.sh"
jobs_list="$here/matrix-jobs.sh"

usage() {
  echo "usage: matrix-verdict.sh <event> <result of changes> <code output of changes> <part>=<result>..." >&2
  exit 2
}

[ "$#" -ge 4 ] || usage
event="$1"
changes="$2"
code="$3"
shift 3

# The jobs of the matrix on a pull request; matrix-jobs.sh refuses an event
# that the workflow does not run on.
bash "$jobs_list" --expected "$event" >/dev/null || usage
pull_request_jobs="$(bash "$jobs_list" --expected pull_request)"

# is_night_part NAME: whether NAME is a part that a pull request skips: no job
# of a pull request is NAME or one of its entries, "NAME (<combination>)".
is_night_part() {
  local job
  [ "$event" = pull_request ] || return 1
  while IFS= read -r job; do
    case "$job" in
      "$1" | "$1 ("*) return 1 ;;
    esac
  done <<<"$pull_request_jobs"
  return 0
}

names=()
results=()
for argument in "$@"; do
  case "$argument" in
    *=*) ;;
    *)
      echo "$CHECK: '$argument' is not <part>=<result>." >&2
      exit 2
      ;;
  esac
  name="${argument%=*}"
  [ -n "$name" ] || usage
  for known in "${names[@]+"${names[@]}"}"; do
    if [ "$known" = "$name" ]; then
      echo "$CHECK: the part '$name' is given twice." >&2
      exit 2
    fi
  done
  names+=("$name")
  results+=("${argument##*=}")
done

# Without a successful change check, or without its answer, nothing says
# whether the parts had to run: the rule says why, once.
case "$changes:$code" in
  success:true | success:false) ;;
  *)
    bash "$rule" "$CHECK" "$changes" "$code" "${results[0]:-missing}" || true
    exit 1
    ;;
esac

failed=0
night=0
for index in "${!names[@]}"; do
  name="${names[$index]}"
  result="${results[$index]}"
  if [ -z "$result" ]; then
    echo "$CHECK: $name: missing" >&2
    failed=$((failed + 1))
  elif is_night_part "$name"; then
    night=$((night + 1))
    if [ "$result" != skipped ]; then
      echo "$CHECK: $name: $result on a pull request, where it runs at night and on demand only" >&2
      failed=$((failed + 1))
    fi
  elif ! bash "$rule" "$CHECK" "$changes" "$code" "$result" >/dev/null 2>&1; then
    echo "$CHECK: $name: $result" >&2
    failed=$((failed + 1))
  fi
done

if [ "$failed" -gt 0 ]; then
  if [ "$code" = false ]; then
    echo "$CHECK: documentation alone changed, yet $failed part(s) ran or are missing: the change check and the parts disagree." >&2
  else
    echo "$CHECK: $failed part(s) did not pass." >&2
  fi
  exit 1
fi
if [ "$code" = false ]; then
  echo "$CHECK: no file checked by the matrix changed"
elif [ "$night" -gt 0 ]; then
  echo "$CHECK: every part of a pull request passed ($((${#names[@]} - night))); the $night part(s) of the night were skipped."
else
  echo "$CHECK: every part passed (${#names[@]})."
fi
