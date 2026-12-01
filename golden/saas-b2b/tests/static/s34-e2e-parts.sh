#!/usr/bin/env bash
# control: S34
# carries: FR-011; constitution, principle I; tasks.md, ECI-1
#
# The tests on kind run in parts (local/tests/e2e/run.sh, E2E_PART), each on
# its own cluster, so that CELIAN's job e2e-lite can run them side by side. A
# part is a line part_<letter>="<test> <test>..." of run.sh. The split is only
# sound when:
# - every test of local/tests/e2e/ (e<number>-<slug>.sh) is in exactly one
#   part, so that no test is lost when it is added, and none runs twice;
# - every name in a part is a test that exists;
# - the first test of each part brings up (or takes down) its own environment
#   with `must_succeed up` or `must_succeed down`: the runner of a part has
#   nothing on it. The tests after the first may use what the one before
#   leaves, as E13 does; keep such a test after one that leaves the
#   environment up, and not after E21, E22 or E08, which end with task down.
#
# Usage: s34-e2e-parts.sh                  the whole control
#        s34-e2e-parts.sh --run-sh <file>  the same, with this run.sh: the
#          failing cases of tests/static/s34-cases/, each of which must fail
#          with the text of its "# expect:" line.
set -euo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
tests_dir="$root/local/tests/e2e"
run_sh="$tests_dir/run.sh"
cases_dir="$root/tests/static/s34-cases"
self="${BASH_SOURCE[0]}"
own_run=1

if [ "${1:-}" = "--run-sh" ]; then
  [ "$#" -eq 2 ] || {
    echo "usage: s34-e2e-parts.sh [--run-sh <file>]" >&2
    exit 2
  }
  run_sh="$2"
  own_run=0
fi

problems=0
report() {
  problems=$((problems + 1))
  printf '%s: %s\n' "$1" "$2"
}

[ -f "$run_sh" ] || {
  report "$run_sh" "file not found"
  exit 1
}

# One line per part: "<letter> <test> <test>...".
parts="$(sed -n -E 's/^part_([a-z])="([^"]*)"[[:space:]]*$/\1 \2/p' "$run_sh")"
if [ -z "$parts" ]; then
  report "$run_sh" "no part_<letter>=\"...\" line: the tests on kind are not split into parts (tasks.md, ECI-1)"
fi

listed=""
while IFS= read -r line; do
  [ -n "$line" ] || continue
  letter="${line%% *}"
  names="${line#"$letter"}"
  for name in $names; do
    listed="$listed"$'\n'"$name"
    if [ ! -f "$tests_dir/$name" ]; then
      report "$run_sh" "part $letter names $name, which is not a test of local/tests/e2e/"
    fi
  done
done <<<"$parts"

for file in "$tests_dir"/e[0-9][0-9]-*.sh; do
  [ -f "$file" ] || continue
  name="$(basename "$file")"
  count="$(grep -c -x -e "$name" <<<"$listed" || true)"
  if [ "$count" -eq 0 ]; then
    report "$run_sh" "$name is in no part: it would never run"
  elif [ "$count" -gt 1 ]; then
    report "$run_sh" "$name is in $count parts: it would run more than once"
  fi
done

# The first test of a part meets a runner with nothing on it: it must start
# its own environment. The tests after it may use what it leaves (E13 does).
while IFS= read -r line; do
  [ -n "$line" ] || continue
  letter="${line%% *}"
  first="$(printf '%s\n' "${line#"$letter"}" | awk '{ print $1 }')"
  [ -f "$tests_dir/$first" ] || continue
  if ! grep -q -E 'must_succeed (up|down)([[:space:]]|$)' "$tests_dir/$first"; then
    report "$run_sh" "$first starts part $letter but has no \`must_succeed up\` or \`must_succeed down\`: it relies on the state that a test before it leaves"
  fi
done <<<"$parts"

# The failing cases run this script alone, with their own run.sh.
if [ "$own_run" -eq 1 ] && [ -d "$cases_dir" ]; then
  found=0
  for case_file in "$cases_dir"/*.txt; do
    [ -f "$case_file" ] || continue
    found=$((found + 1))
    expect="$(awk -v key='# expect: ' 'NR > 10 { exit } index($0, key) == 1 { print substr($0, length(key) + 1); exit }' "$case_file")"
    if [ -z "$expect" ]; then
      report "$case_file" "no '# expect:' line"
    elif out="$(bash "$self" --run-sh "$case_file" 2>&1)"; then
      report "$case_file" "accepted, yet it is a failing case: $expect"
    elif ! printf '%s\n' "$out" | grep -F -q -e "$expect"; then
      report "$case_file" "refused, but no message holds: $expect"
    fi
  done
  if [ "$found" -eq 0 ]; then
    report "$cases_dir" "holds no failing case"
  fi
fi

[ "$problems" -eq 0 ]
