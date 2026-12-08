#!/usr/bin/env bash
# Tests of the verdict of the blueprint matrix (spec 003, T012; FR-006, FR-015;
# D24, contracts/matrix-verdict.md), with no network and no container engine:
# - scripts/ci/matrix-verdict.sh on each line of the table of the contract,
#   with its output: a part that did not pass is named, with its result;
# - the shape of the job blueprint-matrix in .github/workflows/blueprint-matrix.yml:
#   it keeps the required name, runs with if: always(), needs changes and every
#   kind of part, and gives the script the result of each kind under its name,
#   the name of its job without the combination of a matrix entry; no part
#   takes that name, and no other job of any workflow does; the parts
#   matrix-ci (<combination>), which replay the CI of a render on each
#   combination (spec 004, T002; E29-6), are among them, and so are the
#   parts matrix-trial (<combination>), which play the path of the plugin
#   with the CLI (spec 004, T019);
# - .github/rulesets/main.json requires blueprint-matrix and names no part.
#
# Usage: bash tests/ci/matrix-verdict-test.sh
set -euo pipefail

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(CDPATH='' cd -- "$here/../.." && pwd)"
verdict="$root/scripts/ci/matrix-verdict.sh"
workflow="$root/.github/workflows/blueprint-matrix.yml"
ruleset="$root/.github/rulesets/main.json"
readonly REQUIRED="blueprint-matrix"
readonly SKIPPED_LINE="blueprint-matrix: no file checked by the matrix changed"
# The end of the name of a matrix job: each entry gets its combination there.
# tests/ci/matrix-workflow-test.sh checks that each matrix lists the five
# combinations.
# shellcheck disable=SC2016 # the text of the workflow, matched as written
readonly EACH=' (${{ matrix.combination }})'
readonly CI_PART="matrix-ci$EACH"
readonly TRIAL_PART="matrix-trial$EACH"

failures=0
fail() {
  failures=$((failures + 1))
  printf 'FAIL: %s\n' "$1"
}

block_has() {
  local text="$1"
  shift
  grep -q "$@" <<<"$text"
}

# --- verdict -----------------------------------------------------------------------

# A matrix of three parts, named as the jobs are.
readonly S1="matrix-static (local-lite)"
readonly S2="matrix-static (gcp-only)"
readonly B1="matrix-boot (local-lite)"

out=""
status=0
# run_verdict ARG...: sets out and status.
run_verdict() {
  status=0
  out="$(bash "$verdict" "$@" 2>&1)" || status=$?
}

# expect NAME ok|refused [TEXT...]: the last run passed or failed, and its
# output holds each TEXT.
expect() {
  local name="$1" expected="$2" text
  shift 2
  if [ "$expected" = ok ] && [ "$status" -ne 0 ]; then
    fail "$name: refused (exit $status), expected the verdict ok. Output: $out"
  elif [ "$expected" = refused ] && [ "$status" -eq 0 ]; then
    fail "$name: accepted, expected a refusal. Output: $out"
  fi
  for text in "$@"; do
    grep -q -F -x -e "$text" <<<"$out" || fail "$name: no line \"$text\". Output: $out"
  done
}

if [ ! -f "$verdict" ]; then
  fail "scripts/ci/matrix-verdict.sh is missing"
else
  run_verdict success true "$S1=success" "$S2=success" "$B1=success"
  expect "every part passed" ok

  run_verdict success true "$S1=success" "$S2=failure" "$B1=success"
  expect "a static part failed" refused "blueprint-matrix: $S2: failure"

  run_verdict success true "$S1=success" "$S2=success" "$B1=cancelled"
  expect "a boot part was cancelled, or ran out of time" refused "blueprint-matrix: $B1: cancelled"

  run_verdict success true "$S1=success" "$S2=" "$B1=success"
  expect "a part is missing" refused "blueprint-matrix: $S2: missing"

  run_verdict success true "$S1=failure" "$S2=success" "$B1=failure"
  expect "two parts failed, both named" refused "blueprint-matrix: $S1: failure" "blueprint-matrix: $B1: failure"

  run_verdict success false "$S1=skipped" "$S2=skipped" "$B1=skipped"
  expect "documentation alone, every part skipped" ok "$SKIPPED_LINE"

  run_verdict success true "$S1=skipped" "$S2=success" "$B1=success"
  expect "a part skipped though code changed" refused "blueprint-matrix: $S1: skipped"

  run_verdict success false "$S1=skipped" "$S2=success" "$B1=skipped"
  expect "documentation alone, yet a part ran" refused "blueprint-matrix: $S2: success"

  run_verdict failure "" "$S1=skipped" "$S2=skipped" "$B1=skipped"
  expect "the change check failed" refused

  run_verdict cancelled "" "$S1=skipped" "$S2=skipped" "$B1=skipped"
  expect "the change check was cancelled" refused

  run_verdict success "" "$S1=skipped" "$S2=skipped" "$B1=skipped"
  expect "no answer of the change check" refused

  run_verdict success true
  expect "no part at all" refused

  run_verdict success true "$S1"
  expect "a part without its result" refused

  run_verdict success true "$S1=success" "$S1=success"
  expect "the same part twice" refused

  run_verdict success
  expect "too few arguments" refused
fi

# --- workflow ----------------------------------------------------------------------

job_ids() {
  awk '
    /^jobs:/ { inside = 1; next }
    inside && /^[^ #]/ { exit }
    inside && /^  [A-Za-z0-9_-]+:[ ]*$/ { sub(/^  /, ""); sub(/:[ ]*$/, ""); print }
  ' "$1"
}

job_block() {
  awk -v head="  $2:" '
    $0 == head { inside = 1; next }
    inside && /^  [A-Za-z0-9_-]+:/ { exit }
    inside && /^[^ #]/ { exit }
    inside { print }
  ' "$1"
}

if [ ! -f "$workflow" ]; then
  fail ".github/workflows/blueprint-matrix.yml is missing"
else
  aggregate="$(job_block "$workflow" "$REQUIRED")"
  if [ -z "$aggregate" ]; then
    fail "the workflow has no job $REQUIRED"
  else
    block_has "$aggregate" -x -e "    name: $REQUIRED" ||
      fail "the job $REQUIRED does not carry the name $REQUIRED that the ruleset requires"
    block_has "$aggregate" -x -e '    if: always()' ||
      fail "the job $REQUIRED has no if: always(): a failed or skipped part would skip it and leave the check pending"
    block_has "$aggregate" -x -e '      - changes' ||
      fail "the job $REQUIRED does not need changes"
    # shellcheck disable=SC2016 # the text of the workflow, matched as written
    block_has "$aggregate" -F -e 'scripts/ci/matrix-verdict.sh "$CHANGES_RESULT" "$CODE"' ||
      fail "the job $REQUIRED does not call scripts/ci/matrix-verdict.sh with the result and the output of changes"
    # shellcheck disable=SC2016 # the text of the workflow, matched as written
    block_has "$aggregate" -x -F -e '          CHANGES_RESULT: ${{ needs.changes.result }}' ||
      fail "the job $REQUIRED does not read the result of changes"
    # shellcheck disable=SC2016 # the text of the workflow, matched as written
    block_has "$aggregate" -x -F -e '          CODE: ${{ needs.changes.outputs.code }}' ||
      fail "the job $REQUIRED does not read the code output of changes"
  fi

  # Every part: a job whose name starts with matrix-. The verdict needs it and
  # gives the script its result under its name, without the combination of a
  # matrix entry.
  parts=0
  while IFS= read -r id; do
    [ "$id" != "$REQUIRED" ] || continue
    name="$(job_block "$workflow" "$id" | sed -n -E 's/^    name: (.*)$/\1/p' | head -n 1)"
    case "$name" in
      "$REQUIRED" | "$REQUIRED "*) fail "the part $id carries the required name: $name" ;;
    esac
    case "$name" in
      matrix-*) ;;
      *) continue ;;
    esac
    parts=$((parts + 1))
    [ -n "$aggregate" ] || continue
    name="${name%"$EACH"}"
    block_has "$aggregate" -x -e "      - $id" ||
      fail "the job $REQUIRED does not need the part $id ($name)"
    variable="$(sed -n -E "s/^          ([A-Z0-9_]+): \\$\\{\\{ needs\\.$id\\.result \\}\\}$/\\1/p" <<<"$aggregate" | head -n 1)"
    if [ -z "$variable" ]; then
      fail "the job $REQUIRED does not read needs.$id.result"
    else
      block_has "$aggregate" -F -e "\"$name=\$$variable\"" ||
        fail "the job $REQUIRED does not give the script \"$name=\$$variable\""
    fi
  done < <(job_ids "$workflow")
  [ "$parts" -gt 0 ] || fail "the workflow has no part named matrix-..."

  # The parts that replay the CI of a render (spec 004, T002; RS-09) exist, so
  # the loop above holds them in the verdict: a red first push of a generated
  # project fails blueprint-matrix.
  grep -q -x -F -e "    name: $CI_PART" "$workflow" ||
    fail "the workflow has no part $CI_PART, which the verdict must hold (RS-09)"

  # The parts that play the path of the plugin (spec 004, T019; FR-018, SC-002,
  # SC-007): a trial that fails, on any combination, fails blueprint-matrix.
  grep -q -x -F -e "    name: $TRIAL_PART" "$workflow" ||
    fail "the workflow has no part $TRIAL_PART, which the verdict must hold (T019)"
fi

# One job of that name, all workflows together.
count="$(cat "$root"/.github/workflows/*.yml | grep -c -x -e "    name: $REQUIRED" || true)"
[ "$count" -eq 1 ] || fail "$count jobs carry the name $REQUIRED; the ruleset needs exactly one"

# --- ruleset -----------------------------------------------------------------------

grep -q -F -e "\"context\": \"$REQUIRED\"" "$ruleset" ||
  fail "the ruleset of main does not require $REQUIRED"
if grep -q -E -e '"context": "(matrix-|blueprint-matrix \()' "$ruleset"; then
  fail "the ruleset of main requires a part: $REQUIRED stands for all of them"
fi
# E16 on the golden repo (decision of the DSI of 2026-12-03, T014). Since lot 6
# it skips on documentation alone, and a skipped job reports a success.
grep -q -F -e '"context": "gcp-on-kind"' "$ruleset" ||
  fail "the ruleset of main does not require gcp-on-kind"
# Every required check comes from the GitHub Actions app: integration_id 15368
# (https://docs.github.com/en/rest/repos/rules, "The optional integration ID
# that this status check must originate from", read on 2026-12-03; the id read
# on api.github.com/apps/github-actions by the DSI on 2026-12-03). Another app
# cannot then post a status of the same name. One context per object, and the
# id on the line after it, as the file is written.
unpinned="$(awk '
  pending != "" { if ($0 !~ /^[ ]*"integration_id": 15368$/) print pending; pending = ""; next }
  /^[ ]*"context": / { line = $0; sub(/^[ ]*"context": /, "", line); sub(/,$/, "", line); pending = line }
  END { if (pending != "") print pending }
' "$ruleset")"
[ -z "$unpinned" ] ||
  fail "these required checks of main do not carry \"integration_id\": 15368 on the next line: $(tr '\n' ' ' <<<"$unpinned")"

if [ "$failures" -gt 0 ]; then
  printf '%s failure(s).\n' "$failures"
  exit 1
fi
printf 'matrix-verdict-test: all cases pass.\n'
