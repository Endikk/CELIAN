#!/usr/bin/env bash
# Each job of the run of blueprint-matrix, judged on its own (S45-1, security
# review of lot 6; contracts/matrix-verdict.md). needs gives the verdict one
# result per kind of part, for the three or five entries of its matrix, and
# GitHub does not document how it merges them: an entry cancelled before it
# started, or the re-run of one failed entry among several, has been seen to
# leave that result green. So the job blueprint-matrix also lists the jobs of
# its run through the REST API, the latest execution of each, and gives them
# here.
#
# Usage: matrix-jobs.sh <full> < jobs        one line "<name><TAB><conclusion>" per job
#        matrix-jobs.sh --expected <full>    the jobs of the matrix of that run, one per line
#
# <full> is CI_FULL, true or false, which the workflow computes in env: from
# the condition of the jobs of the night (decisions of 2026-12-09). false is a
# light run, a pull request without the label ci:full: it runs the jobs of
# LIGHT_JOBS. true is a full run, the night, on demand or a pull request
# labelled ci:full: it runs those and the jobs of FULL_ONLY_JOBS. Any other
# value is a wrong call, so the check fails.
#
# Every job of the matrix of that run must be listed once, with the
# conclusion success. changes and blueprint-matrix are left to
# matrix-verdict.sh: the first is judged there, the second is the job that
# runs this script. Any other name fails on a full run, so a job added to the
# workflow blocks until this list follows it; tests/ci/matrix-workflow-test.sh
# keeps the lists equal to the matrices of the workflow. On a light run, any
# other name must have the conclusion skipped: the jobs of the night skip
# there, and the name that the API gives to a matrix job skipped before its
# entries exist is not documented, so it is not matched. The exact count makes
# the check fail by default: an empty or partial listing never passes.
#
# Exits 0 when every job of the matrix of the run succeeded; 1 otherwise,
# with one line "blueprint-matrix: <job>: <problem>" per problem; 2 on a wrong
# call or a line without a tab.
set -euo pipefail

readonly CHECK="blueprint-matrix"
readonly TAB=$'\t'
OTHER_JOBS=("changes" "blueprint-matrix")
LIGHT_JOBS=(
  "matrix-static (local-lite)"
  "matrix-static (local-standard)"
  "matrix-static (both-lite)"
  "matrix-static (both-standard)"
  "matrix-static (gcp-only)"
  "matrix-static (both-medium)"
  "matrix-static (gcp-large)"
  "matrix-ci (local-lite)"
  "matrix-ci (local-standard)"
  "matrix-ci (both-lite)"
  "matrix-ci (both-standard)"
  "matrix-ci (gcp-only)"
)
FULL_ONLY_JOBS=(
  "matrix-boot (local-lite)"
  "matrix-boot (local-standard)"
  "matrix-boot (both-lite)"
  "matrix-update"
  "matrix-trial (local-lite)"
  "matrix-trial (local-standard)"
  "matrix-trial (both-lite)"
  "matrix-trial (both-standard)"
  "matrix-trial (gcp-only)"
)

usage() {
  echo "usage: matrix-jobs.sh <full> < jobs, or matrix-jobs.sh --expected <full>; <full>: true or false" >&2
  exit 2
}

expected_mode=0
if [ "$#" -eq 2 ] && [ "$1" = --expected ]; then
  expected_mode=1
  shift
fi
[ "$#" -eq 1 ] || usage
case "$1" in
  false)
    EXPECTED=("${LIGHT_JOBS[@]}")
    RUN="a light run"
    ;;
  true)
    EXPECTED=("${LIGHT_JOBS[@]}" "${FULL_ONLY_JOBS[@]}")
    RUN="a full run"
    ;;
  *) usage ;;
esac
readonly FULL="$1" RUN

if [ "$expected_mode" -eq 1 ]; then
  printf '%s\n' "${EXPECTED[@]}"
  exit 0
fi

names=()
conclusions=()
while IFS= read -r line || [ -n "$line" ]; do
  [ -n "$line" ] || continue
  case "$line" in
    *"$TAB"*) ;;
    *)
      echo "$CHECK: '$line' is not <name><TAB><conclusion>." >&2
      exit 2
      ;;
  esac
  names+=("${line%%"$TAB"*}")
  conclusions+=("${line#*"$TAB"}")
done

# is_one_of NAME ITEM...: whether NAME is one of the items.
is_one_of() {
  local name="$1" item
  shift
  for item in "$@"; do
    [ "$item" != "$name" ] || return 0
  done
  return 1
}

problems=0
problem() {
  echo "$CHECK: $1: $2" >&2
  problems=$((problems + 1))
}

index=0
while [ "$index" -lt "${#names[@]}" ]; do
  name="${names[$index]}"
  conclusion="${conclusions[$index]}"
  if is_one_of "$name" "${EXPECTED[@]}" "${OTHER_JOBS[@]}"; then
    :
  elif [ "$FULL" = true ]; then
    problem "$name" "not a job of the matrix"
  elif [ "$conclusion" != skipped ]; then
    problem "$name" "ran in a light run (${conclusion:-no conclusion}): a job of a full run only"
  fi
  index=$((index + 1))
done

for job in "${EXPECTED[@]}"; do
  count=0
  conclusion=""
  index=0
  while [ "$index" -lt "${#names[@]}" ]; do
    if [ "${names[$index]}" = "$job" ]; then
      count=$((count + 1))
      conclusion="${conclusions[$index]}"
    fi
    index=$((index + 1))
  done
  if [ "$count" -eq 0 ]; then
    problem "$job" missing
  elif [ "$count" -gt 1 ]; then
    problem "$job" "listed $count times"
  elif [ -z "$conclusion" ]; then
    problem "$job" "no conclusion"
  elif [ "$conclusion" != success ]; then
    problem "$job" "$conclusion"
  fi
done

if [ "$problems" -gt 0 ]; then
  echo "$CHECK: $problems problem(s) among the jobs of the matrix in this run." >&2
  exit 1
fi
echo "$CHECK: the ${#EXPECTED[@]} jobs of the matrix of $RUN succeeded in this run."
