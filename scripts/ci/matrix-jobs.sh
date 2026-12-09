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
# Usage: matrix-jobs.sh < jobs        one line "<name><TAB><conclusion>" per job
#        matrix-jobs.sh --expected    the jobs of the matrix, one per line
#
# Every job of the matrix must be listed once, with the conclusion success.
# changes and blueprint-matrix are left to matrix-verdict.sh: the first is
# judged there, the second is the job that runs this script. Any other name
# fails, so a job added to the workflow blocks the merge until this list
# follows it; tests/ci/matrix-workflow-test.sh keeps the list equal to the
# matrices of the workflow. The exact count makes the check fail by default:
# an empty or partial listing never passes.
#
# Exits 0 when every job of the matrix succeeded; 1 otherwise, with one line
# "blueprint-matrix: <job>: <problem>" per problem; 2 on a wrong call or a line
# without a tab.
set -euo pipefail

readonly CHECK="blueprint-matrix"
readonly TAB=$'\t'
OTHER_JOBS=("changes" "blueprint-matrix")
EXPECTED=(
  "matrix-static (local-lite)"
  "matrix-static (local-standard)"
  "matrix-static (both-lite)"
  "matrix-static (both-standard)"
  "matrix-static (gcp-only)"
  "matrix-static (both-medium)"
  "matrix-static (gcp-large)"
  "matrix-boot (local-lite)"
  "matrix-boot (local-standard)"
  "matrix-boot (both-lite)"
  "matrix-update"
  "matrix-ci (local-lite)"
  "matrix-ci (local-standard)"
  "matrix-ci (both-lite)"
  "matrix-ci (both-standard)"
  "matrix-ci (gcp-only)"
  "matrix-trial (local-lite)"
  "matrix-trial (local-standard)"
  "matrix-trial (both-lite)"
  "matrix-trial (both-standard)"
  "matrix-trial (gcp-only)"
)

usage() {
  echo "usage: matrix-jobs.sh < jobs, or matrix-jobs.sh --expected" >&2
  exit 2
}

if [ "$#" -eq 1 ] && [ "$1" = --expected ]; then
  printf '%s\n' "${EXPECTED[@]}"
  exit 0
fi
[ "$#" -eq 0 ] || usage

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
  is_one_of "$name" "${EXPECTED[@]}" "${OTHER_JOBS[@]}" || problem "$name" "not a job of the matrix"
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
echo "$CHECK: the ${#EXPECTED[@]} jobs of the matrix succeeded in this run."
