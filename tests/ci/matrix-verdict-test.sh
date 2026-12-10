#!/usr/bin/env bash
# Tests of the verdict of the blueprint matrix (spec 003, T012; FR-006, FR-015;
# D24, contracts/matrix-verdict.md), with no network and no container engine:
# - scripts/ci/matrix-verdict.sh on each line of the table of the contract,
#   with its output: a part that did not pass is named, with its result. Its
#   first argument is CI_FULL (decision of 2026-12-09): false on a light run,
#   a pull request with no label or another one than ci:full, where the parts
#   of the night (boot, update, trial) must be skipped and the others pass as
#   before; true on a full run, the night, on demand or a pull request
#   labelled ci:full, where every part must pass. Its second argument is PIN,
#   true when the pull request changes apps/plugin/celian.pin: a light run
#   then fails and says to label it ci:full (F1, verdict of [SECU] of
#   2026-12-09);
# - scripts/ci/changed-pin.sh, which tells from the changed files whether the
#   pin of the plugin changed, and the job changes that calls it;
# - the shape of the job blueprint-matrix in .github/workflows/blueprint-matrix.yml:
#   it keeps the required name, runs with if: always(), needs changes and every
#   kind of part, and gives the script the result of each kind under its name,
#   the name of its job without the combination of a matrix entry; no part
#   takes that name, and no other job of any workflow does; the parts
#   matrix-ci (<combination>), which replay the CI of a render on each
#   combination (spec 004, T002; E29-6), are among them, and so are the
#   parts matrix-trial (<combination>), which play the path of the plugin
#   with the CLI (spec 004, T019);
# - scripts/ci/matrix-jobs.sh, which judges each job of the run as the API
#   lists it (S45-1): every job of the matrix of the run, once and in
#   success, or the verdict fails and names the job; on a light run, the 12
#   jobs of matrix-static and matrix-ci, and any other job listed must be
#   skipped, whatever name the API gives it; on a full run, the 21; and the
#   step of the job blueprint-matrix that calls it, with a token that reads
#   the jobs of the run and every expression in env:, none in run:, CI_FULL
#   included;
# - .github/rulesets/main.json requires blueprint-matrix and names no part;
# - gcp-on-kind, a job of the night, runs when the job changes fails (S45-2).
#
# Usage: bash tests/ci/matrix-verdict-test.sh
set -euo pipefail

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(CDPATH='' cd -- "$here/../.." && pwd)"
verdict="$root/scripts/ci/matrix-verdict.sh"
jobs_check="$root/scripts/ci/matrix-jobs.sh"
workflow="$root/.github/workflows/blueprint-matrix.yml"
golden_workflow="$root/.github/workflows/golden-saas-b2b.yml"
ruleset="$root/.github/rulesets/main.json"
readonly REQUIRED="blueprint-matrix"
readonly SKIPPED_LINE="blueprint-matrix: no file checked by the matrix changed"
readonly PIN_LINE="blueprint-matrix: this pull request changes apps/plugin/celian.pin, so it plays the whole matrix: label it ci:full (S45-4)."
pin_check="$root/scripts/ci/changed-pin.sh"
# The end of the name of a matrix job: each entry gets its combination there.
# tests/ci/matrix-workflow-test.sh checks that each matrix lists the five
# combinations.
# shellcheck disable=SC2016 # the text of the workflow, matched as written
readonly EACH=' (${{ matrix.combination }})'
readonly CI_PART="matrix-ci$EACH"
readonly TRIAL_PART="matrix-trial$EACH"
# The condition of a full run, as tests/ci/pr-light-test.sh reads it, and the
# env: line that gives it to both steps of the verdict.
readonly FULL_RUN="github.event_name != 'pull_request' || contains(github.event.pull_request.labels.*.name, 'ci:full') || github.event.label.name == 'ci:full'"
readonly CI_FULL_LINE="          CI_FULL: \${{ $FULL_RUN }}"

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
  # A full run (CI_FULL=true): the night, on demand, or a pull request
  # labelled ci:full. Every part runs and must pass.
  run_verdict true false success true "$S1=success" "$S2=success" "$B1=success"
  expect "every part passed" ok

  run_verdict true false success true "$S1=success" "$S2=failure" "$B1=success"
  expect "a static part failed" refused "blueprint-matrix: $S2: failure"

  run_verdict true false success true "$S1=success" "$S2=success" "$B1=cancelled"
  expect "a boot part was cancelled, or ran out of time" refused "blueprint-matrix: $B1: cancelled"

  run_verdict true false success true "$S1=success" "$S2=" "$B1=success"
  expect "a part is missing" refused "blueprint-matrix: $S2: missing"

  run_verdict true false success true "$S1=failure" "$S2=success" "$B1=failure"
  expect "two parts failed, both named" refused "blueprint-matrix: $S1: failure" "blueprint-matrix: $B1: failure"

  run_verdict true false success true "$S1=skipped" "$S2=success" "$B1=success"
  expect "a part skipped though code changed" refused "blueprint-matrix: $S1: skipped"

  run_verdict true false success true "$S1=success" "$S2=success" "$B1=skipped"
  expect "a part of the night skipped on a full run" refused "blueprint-matrix: $B1: skipped"

  run_verdict true "" failure "" "$S1=skipped" "$S2=skipped" "$B1=skipped"
  expect "the change check failed" refused

  run_verdict true "" cancelled "" "$S1=skipped" "$S2=skipped" "$B1=skipped"
  expect "the change check was cancelled" refused

  run_verdict true false success "" "$S1=skipped" "$S2=skipped" "$B1=skipped"
  expect "no answer of the change check" refused

  # The kinds of part, as the job blueprint-matrix names them.
  pr_parts() {
    printf '%s\n' "matrix-static=$1" "matrix-ci=$2" "matrix-boot=$3" "matrix-update=$4" "matrix-trial=$5"
  }

  # A pull request labelled ci:full: a full run, so the parts of the night
  # run there and must pass.
  # shellcheck disable=SC2046 # one argument per line of pr_parts, none with a space
  run_verdict true false success true $(pr_parts success success success success success)
  expect "ci:full, every part passed" ok "blueprint-matrix: every part passed (5)."

  # shellcheck disable=SC2046 # one argument per line of pr_parts, none with a space
  run_verdict true false success true $(pr_parts success success skipped skipped skipped)
  expect "ci:full, yet the parts of the night skipped" refused \
    "blueprint-matrix: matrix-boot: skipped" "blueprint-matrix: matrix-update: skipped" "blueprint-matrix: matrix-trial: skipped"

  # shellcheck disable=SC2046 # one argument per line of pr_parts, none with a space
  run_verdict true false success true $(pr_parts success success success failure success)
  expect "ci:full, the update trial failed" refused "blueprint-matrix: matrix-update: failure"

  # shellcheck disable=SC2046 # one argument per line of pr_parts, none with a space
  run_verdict true false success false $(pr_parts skipped skipped skipped skipped skipped)
  expect "ci:full on documentation alone, every part skipped" ok "$SKIPPED_LINE"

  # A light run (CI_FULL=false): a pull request without ci:full, with no label
  # or another one. The parts of the night skip, the others pass as before.
  # shellcheck disable=SC2046 # one argument per line of pr_parts, none with a space
  run_verdict false false success true $(pr_parts success success skipped skipped skipped)
  expect "a pull request without a label, its parts passed and those of the night skipped" ok \
    "blueprint-matrix: every part of a light run passed (2); the 3 part(s) of a full run were skipped."

  # shellcheck disable=SC2046 # one argument per line of pr_parts, none with a space
  run_verdict false false success true $(pr_parts success success skipped skipped skipped)
  expect "a pull request with another label, the same as without one" ok

  # shellcheck disable=SC2046 # one argument per line of pr_parts, none with a space
  run_verdict false false success true $(pr_parts success success success skipped skipped)
  expect "a part of the night ran on a light run" refused \
    "blueprint-matrix: matrix-boot: success in a light run, where it runs on a full run only"

  # shellcheck disable=SC2046 # one argument per line of pr_parts, none with a space
  run_verdict false false success true $(pr_parts success success skipped skipped failure)
  expect "a part of the night failed on a light run" refused \
    "blueprint-matrix: matrix-trial: failure in a light run, where it runs on a full run only"

  # shellcheck disable=SC2046 # one argument per line of pr_parts, none with a space
  run_verdict false false success true $(pr_parts success success skipped "" skipped)
  expect "a part of the night missing on a light run" refused "blueprint-matrix: matrix-update: missing"

  # shellcheck disable=SC2046 # one argument per line of pr_parts, none with a space
  run_verdict false false success true $(pr_parts success skipped skipped skipped skipped)
  expect "a part of a light run skipped though code changed" refused "blueprint-matrix: matrix-ci: skipped"

  # shellcheck disable=SC2046 # one argument per line of pr_parts, none with a space
  run_verdict false false success true $(pr_parts failure success skipped skipped skipped)
  expect "a part of a light run failed" refused "blueprint-matrix: matrix-static: failure"

  # shellcheck disable=SC2046 # one argument per line of pr_parts, none with a space
  run_verdict false false success false $(pr_parts skipped skipped skipped skipped skipped)
  expect "documentation alone, every part skipped" ok "$SKIPPED_LINE"

  # shellcheck disable=SC2046 # one argument per line of pr_parts, none with a space
  run_verdict false false success false $(pr_parts skipped success skipped skipped skipped)
  expect "documentation alone, yet a part ran" refused "blueprint-matrix: matrix-ci: success"

  # shellcheck disable=SC2046 # one argument per line of pr_parts, none with a space
  run_verdict false "" failure "" $(pr_parts skipped skipped skipped skipped skipped)
  expect "the change check failed on a light run" refused

  # The pin of the plugin (F1, verdict of [SECU] of 2026-12-09): a pull
  # request that changes apps/plugin/celian.pin plays the whole matrix, so a
  # light run fails and says to label it ci:full.
  # shellcheck disable=SC2046 # one argument per line of pr_parts, none with a space
  run_verdict false true success true $(pr_parts success success skipped skipped skipped)
  expect "the pin changed on a light run" refused "$PIN_LINE"

  # shellcheck disable=SC2046 # one argument per line of pr_parts, none with a space
  run_verdict false true success true $(pr_parts success success success success success)
  expect "the pin changed, every part ran, yet CI_FULL is false" refused "$PIN_LINE"

  # shellcheck disable=SC2046 # one argument per line of pr_parts, none with a space
  run_verdict true true success true $(pr_parts success success success success success)
  expect "the pin changed on a pull request labelled ci:full" ok "blueprint-matrix: every part passed (5)."

  # shellcheck disable=SC2046 # one argument per line of pr_parts, none with a space
  run_verdict true true success true $(pr_parts success success skipped skipped skipped)
  expect "the pin changed, ci:full, yet the parts of the night skipped" refused "blueprint-matrix: matrix-boot: skipped"

  # PIN: true or false once the change check answered, nothing else.
  for value in yes "" True 1; do
    # shellcheck disable=SC2046 # one argument per line of pr_parts, none with a space
    run_verdict false "$value" success true $(pr_parts success success skipped skipped skipped)
    expect "PIN='$value'" refused
  done

  # CI_FULL: true or false, given first, nothing else.
  for value in yes "" True pull_request; do
    run_verdict "$value" false success true "$S1=success" "$S2=success" "$B1=success"
    expect "CI_FULL='$value'" refused
  done

  run_verdict success true "$S1=success" "$S2=success" "$B1=success"
  expect "no CI_FULL" refused

  run_verdict true false success true
  expect "no part at all" refused

  run_verdict true false success true "$S1"
  expect "a part without its result" refused

  run_verdict true false success true "$S1=success" "$S1=success"
  expect "the same part twice" refused

  run_verdict true success
  expect "too few arguments" refused
fi

# --- the pin of the plugin -----------------------------------------------------------

# expect_pin NAME EXPECTED PATH...: the paths go in, one per line.
expect_pin() {
  local name="$1" expected="$2" got
  shift 2
  if ! got="$(printf '%s\n' "$@" | bash "$pin_check" 2>&1)"; then
    fail "$name: changed-pin.sh failed: $got"
    return
  fi
  [ "$got" = "pin=$expected" ] || fail "$name: expected pin=$expected, got: $got"
}

if [ ! -f "$pin_check" ]; then
  fail "scripts/ci/changed-pin.sh is missing"
else
  expect_pin "the pin alone" true apps/plugin/celian.pin
  expect_pin "the pin among other files" true docs/vision.md apps/plugin/celian.pin apps/cli/pyproject.toml
  expect_pin "another file of the plugin" false apps/plugin/scripts/celian
  # A release of the plugin changes its version, pin or not (#176).
  expect_pin "the manifest of the plugin" true apps/plugin/.claude-plugin/plugin.json
  expect_pin "a name that ends like the manifest" false other/apps/plugin/.claude-plugin/plugin.json
  expect_pin "documentation alone" false ROADMAP.md docs/adr/ADR-017-ci.md
  expect_pin "a name that ends like the pin" false other/apps/plugin/celian.pin
  expect_pin "a name that starts like the pin" false apps/plugin/celian.pin.orig
  # No path at all: the diff could not be read, so the pin may have changed.
  got="$(printf '' | bash "$pin_check" 2>&1)" || got="the script failed: $got"
  [ "$got" = "pin=true" ] || fail "no changed file: expected pin=true, got: $got"
  # The paths above are the files the launcher and the plugin read: a move of
  # one of them would leave changed-pin.sh watching nothing.
  for watched in apps/plugin/celian.pin apps/plugin/.claude-plugin/plugin.json; do
    [ -f "$root/$watched" ] || fail "changed-pin.sh watches $watched, which does not exist"
  done
  # shellcheck disable=SC2016 # the literal text of the launcher, not expanded
  grep -qF '"$plugin_root/celian.pin"' "$root/apps/plugin/scripts/celian" \
    || fail "apps/plugin/scripts/celian no longer reads \$plugin_root/celian.pin: update changed-pin.sh"
fi

# --- jobs of the run -------------------------------------------------------------

# The twenty-one jobs of the matrix, written here apart from the list of the
# script: tests/ci/matrix-workflow-test.sh checks that list against the
# matrices of the workflow.
readonly ALL_COMBINATIONS="local-lite local-standard both-lite both-standard gcp-only"
# The static part alone also renders a medium and a large load (2026-12-09).
readonly STATIC_COMBINATIONS="$ALL_COMBINATIONS both-medium gcp-large"
readonly BOOT_ONLY="local-lite local-standard both-lite"
matrix_jobs() {
  local kind combination
  for combination in $STATIC_COMBINATIONS; do printf 'matrix-static (%s)\n' "$combination"; done
  for combination in $BOOT_ONLY; do printf 'matrix-boot (%s)\n' "$combination"; done
  printf 'matrix-update\n'
  for kind in ci trial; do
    for combination in $ALL_COMBINATIONS; do printf 'matrix-%s (%s)\n' "$kind" "$combination"; done
  done
}

# The jobs of a run where every part passed, as the step gives them to the
# script while blueprint-matrix runs: changes done, blueprint-matrix with no
# conclusion yet.
green="$(
  printf 'changes\tsuccess\n'
  matrix_jobs | awk '{ printf "%s\tsuccess\n", $0 }'
  printf 'blueprint-matrix\t\n'
)"

# with JOB CONCLUSION: the green run, JOB with another conclusion.
with() {
  awk -F '\t' -v job="$1" -v conclusion="$2" '$1 == job { $0 = $1 "\t" conclusion } { print }' <<<"$green"
}

# run_jobs CI_FULL TEXT: sets out and status, TEXT on the input of the script.
run_jobs() {
  status=0
  out="$(bash "$jobs_check" "$1" <<<"$2" 2>&1)" || status=$?
}

# The jobs of a light run, a pull request without ci:full: matrix-static and
# matrix-ci (2026-12-09).
pr_jobs() {
  matrix_jobs | grep -E -e '^matrix-(static|ci) '
}
# The jobs of a light run where its parts passed and those of the night
# skipped, under the name that the API gives to a matrix job skipped before
# its entries exist, which GitHub does not document: any name passes, if
# skipped.
# shellcheck disable=SC2016 # the name of the job as the workflow writes it
pr_green="$(
  printf 'changes\tsuccess\n'
  pr_jobs | awk '{ printf "%s\tsuccess\n", $0 }'
  printf 'matrix-boot (${{ matrix.combination }})\tskipped\n'
  printf 'matrix-update\tskipped\n'
  printf 'matrix-trial (${{ matrix.combination }})\tskipped\n'
  printf 'blueprint-matrix\t\n'
)"

# pr_with JOB CONCLUSION: the green run of a pull request, JOB with another
# conclusion.
pr_with() {
  awk -F '\t' -v job="$1" -v conclusion="$2" '$1 == job { $0 = $1 "\t" conclusion } { print }' <<<"$pr_green"
}

if [ ! -f "$jobs_check" ]; then
  fail "scripts/ci/matrix-jobs.sh is missing: no job of the run is judged on its own (S45-1)"
else
  [ "$(matrix_jobs | wc -l | tr -d ' ')" -eq 21 ] || fail "the test does not list the twenty-one jobs of the matrix"
  [ "$(pr_jobs | wc -l | tr -d ' ')" -eq 12 ] || fail "the test does not list the twelve jobs of a light run"
  listed="$(bash "$jobs_check" --expected true 2>&1 | sort || true)"
  [ "$listed" = "$(matrix_jobs | sort)" ] ||
    fail "matrix-jobs.sh --expected true does not give the twenty-one jobs of the matrix: $(tr '\n' ',' <<<"$listed")"
  listed="$(bash "$jobs_check" --expected false 2>&1 | sort || true)"
  [ "$listed" = "$(pr_jobs | sort)" ] ||
    fail "matrix-jobs.sh --expected false does not give the twelve jobs of a light run: $(tr '\n' ',' <<<"$listed")"

  # A full run (CI_FULL=true), the night, on demand or a pull request
  # labelled ci:full: the twenty-one jobs.
  run_jobs true "$green"
  expect "every job of the matrix succeeded" ok "blueprint-matrix: the 21 jobs of the matrix of a full run succeeded in this run."

  run_jobs true "$(with "matrix-boot (both-lite)" cancelled)"
  expect "a combination cancelled before it started" refused "blueprint-matrix: matrix-boot (both-lite): cancelled"

  run_jobs true "$(with "matrix-ci (gcp-only)" failure)"
  expect "a combination still failed after another one passed on a re-run" refused "blueprint-matrix: matrix-ci (gcp-only): failure"

  run_jobs true "$(with "matrix-static (gcp-large)" failure)"
  expect "the large load of the static part failed" refused "blueprint-matrix: matrix-static (gcp-large): failure"

  run_jobs true "$(awk -F '\t' '$1 != "matrix-static (both-medium)"' <<<"$green")"
  expect "the medium load of the static part missing from the run" refused "blueprint-matrix: matrix-static (both-medium): missing"

  run_jobs true "$(with "matrix-static (local-lite)" skipped)"
  expect "a combination skipped though code changed" refused "blueprint-matrix: matrix-static (local-lite): skipped"

  run_jobs true "$(with "matrix-trial (local-lite)" skipped)"
  expect "a combination of the night skipped on a full run" refused "blueprint-matrix: matrix-trial (local-lite): skipped"

  run_jobs true "$(with "matrix-update" skipped)"
  expect "the update trial skipped on a pull request labelled ci:full" refused "blueprint-matrix: matrix-update: skipped"

  run_jobs true "$(with "matrix-update" "")"
  expect "a job with no conclusion yet" refused "blueprint-matrix: matrix-update: no conclusion"

  run_jobs true "$(awk -F '\t' '$1 != "matrix-trial (gcp-only)"' <<<"$green")"
  expect "a combination missing from the run" refused "blueprint-matrix: matrix-trial (gcp-only): missing"

  run_jobs true "$green"$'\n'"matrix-ci (local-lite)"$'\t'"success"
  expect "a combination listed twice" refused "blueprint-matrix: matrix-ci (local-lite): listed 2 times"

  run_jobs true "$green"$'\n'"matrix-static (local-huge)"$'\t'"success"
  expect "a job that the matrix does not have" refused "blueprint-matrix: matrix-static (local-huge): not a job of the matrix"

  run_jobs true "$green"$'\n'"matrix-boot (\${{ matrix.combination }})"$'\t'"skipped"
  expect "on a full run, a skipped job that the matrix does not have" refused \
    "blueprint-matrix: matrix-boot (\${{ matrix.combination }}): not a job of the matrix"

  run_jobs true "$(with "matrix-trial (both-lite)" failure)"$'\n'"lint"$'\t'"success"
  expect "a failed combination and an unknown job, both named" refused \
    "blueprint-matrix: matrix-trial (both-lite): failure" "blueprint-matrix: lint: not a job of the matrix"

  run_jobs true ""
  expect "no job at all" refused "blueprint-matrix: matrix-update: missing"

  run_jobs true "$pr_green"
  expect "ci:full, yet the jobs of the night skipped" refused \
    "blueprint-matrix: matrix-boot (local-lite): missing" "blueprint-matrix: matrix-update: skipped"

  # A light run (CI_FULL=false), a pull request with no label or another one
  # than ci:full: the twelve jobs, and any other skipped.
  run_jobs false "$pr_green"
  expect "a pull request without a label, its jobs passed and those of the night skipped" ok \
    "blueprint-matrix: the 12 jobs of the matrix of a light run succeeded in this run."

  run_jobs false "$(grep -v -E -e '^matrix-(boot|update|trial)' <<<"$pr_green")"
  expect "a light run, the jobs of the night not listed" ok

  run_jobs false "$(grep -v -E -e '^matrix-(boot|update|trial)' <<<"$pr_green")"$'\n'"$(matrix_jobs | grep -E -e '^matrix-(boot|update|trial)' | awk '{ printf "%s\tskipped\n", $0 }')"
  expect "a light run, the jobs of the night listed one by one and skipped" ok

  run_jobs false "$green"
  expect "a light run where the jobs of the night ran" refused \
    "blueprint-matrix: matrix-boot (local-lite): ran in a light run (success): a job of a full run only"

  run_jobs false "$(pr_with "matrix-update" failure)"
  expect "a job of the night failed on a light run" refused \
    "blueprint-matrix: matrix-update: ran in a light run (failure): a job of a full run only"

  run_jobs false "$(pr_with "matrix-update" "")"
  expect "a job of the night still running on a light run" refused \
    "blueprint-matrix: matrix-update: ran in a light run (no conclusion): a job of a full run only"

  run_jobs false "$(pr_with "matrix-ci (gcp-only)" skipped)"
  expect "a job of a light run skipped though code changed" refused "blueprint-matrix: matrix-ci (gcp-only): skipped"

  run_jobs false "$(awk -F '\t' '$1 != "matrix-static (gcp-large)"' <<<"$pr_green")"
  expect "a job of a light run missing from the run" refused "blueprint-matrix: matrix-static (gcp-large): missing"

  run_jobs false "$(pr_with "matrix-static (both-lite)" failure)"
  expect "a job of a light run failed" refused "blueprint-matrix: matrix-static (both-lite): failure"

  run_jobs false "$pr_green"$'\n'"matrix-ci (local-lite)"$'\t'"success"
  expect "a job of a light run listed twice" refused "blueprint-matrix: matrix-ci (local-lite): listed 2 times"

  run_jobs false ""
  expect "a light run, no job at all" refused "blueprint-matrix: matrix-ci (local-lite): missing"

  run_jobs false "matrix-update success"
  expect "a line without a tab" refused

  # CI_FULL: true or false, given once, nothing else.
  for value in yes "" True schedule pull_request; do
    run_jobs "$value" "$green"
    expect "CI_FULL='$value'" refused
  done

  status=0
  out="$(bash "$jobs_check" <<<"$green" 2>&1)" || status=$?
  expect "no CI_FULL" refused

  status=0
  out="$(bash "$jobs_check" true extra </dev/null 2>&1)" || status=$?
  expect "an argument too many" refused

  status=0
  out="$(bash "$jobs_check" --expected 2>&1)" || status=$?
  expect "the expected jobs without CI_FULL" refused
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
    block_has "$aggregate" -F -e 'scripts/ci/matrix-verdict.sh "$CI_FULL" "$PIN" "$CHANGES_RESULT" "$CODE"' ||
      fail "the job $REQUIRED does not call scripts/ci/matrix-verdict.sh with CI_FULL, PIN, the result and the code output of changes"
    # shellcheck disable=SC2016 # the text of the workflow, matched as written
    block_has "$aggregate" -x -F -e '          PIN: ${{ needs.changes.outputs.pin }}' ||
      fail "the job $REQUIRED does not read the pin output of changes in env:"
    # CI_FULL, in the env: of both steps: the verdict and the jobs of the run
    # tell a light run from a full one with it. The expression gives true or
    # false; the label stays in the expression, never in the script.
    fulls="$(grep -c -x -F -e "$CI_FULL_LINE" <<<"$aggregate" || true)"
    [ "$fulls" -eq 2 ] ||
      fail "the job $REQUIRED sets CI_FULL to the condition of a full run in $fulls step(s), expected 2: the verdict and the jobs of the run"
    if block_has "$aggregate" -E -e '^ *EVENT:'; then
      fail "the job $REQUIRED still sets EVENT: CI_FULL replaces it"
    fi
    # shellcheck disable=SC2016 # the text of the workflow, matched as written
    block_has "$aggregate" -x -F -e '          CHANGES_RESULT: ${{ needs.changes.result }}' ||
      fail "the job $REQUIRED does not read the result of changes"
    # shellcheck disable=SC2016 # the text of the workflow, matched as written
    block_has "$aggregate" -x -F -e '          CODE: ${{ needs.changes.outputs.code }}' ||
      fail "the job $REQUIRED does not read the code output of changes"

    # S45-1: the jobs of the run, read by the API with a token that reads the
    # repository and its runs, nothing more.
    block_has "$aggregate" -x -e '      actions: read' ||
      fail "the job $REQUIRED cannot read the jobs of its run (actions: read)"
    if block_has "$aggregate" -E -e '^      [a-z-]+: write$'; then
      fail "the job $REQUIRED writes with its token: it reads the repository and its runs only"
    fi
    for pair in GH_TOKEN=token REPO=repository RUN_ID=run_id RUN_ATTEMPT=run_attempt; do
      line="${pair%%=*}: \${{ github.${pair#*=} }}"
      block_has "$aggregate" -x -F -e "          $line" ||
        fail "the job $REQUIRED does not set in env: $line"
    done
    block_has "$aggregate" -x -F -e "        if: needs.changes.outputs.code == 'true'" ||
      fail "the job $REQUIRED does not read the jobs of the run when code changed"
    # shellcheck disable=SC2016 # the text of the workflow, matched as written
    block_has "$aggregate" -F -e 'gh api --paginate "repos/$REPO/actions/runs/$RUN_ID/jobs"' ||
      fail "the job $REQUIRED does not list the jobs of its run (gh api --paginate .../actions/runs/\$RUN_ID/jobs)"
    # shellcheck disable=SC2016 # the text of the workflow, matched as written
    block_has "$aggregate" -F -e 'bash scripts/ci/matrix-jobs.sh "$CI_FULL" < "$RUNNER_TEMP/jobs"' ||
      fail "the job $REQUIRED does not give the jobs of its run and CI_FULL to scripts/ci/matrix-jobs.sh"
    # Every expression of the job sits in an env: value, none in a run: script:
    # a plain context, or the condition of a full run in CI_FULL.
    # shellcheck disable=SC2016 # the text of the workflow, matched as written
    expressions="$(grep -F -e '${{' <<<"$aggregate" | grep -v -x -F -e "$CI_FULL_LINE" | grep -v -x -E -e '          [A-Z0-9_]+: \$\{\{ [a-z0-9_.]+ \}\}' || true)"
    [ -z "$expressions" ] ||
      fail "the job $REQUIRED has an expression outside an env: value: $expressions"
  fi

  # The job changes tells whether the pin of the plugin changed, from the
  # same list of files as the code output; without that list, on a pull
  # request, the pin may have changed, and outside one it plays no part, a
  # full run playing the whole matrix anyway.
  changes="$(job_block "$workflow" changes)"
  # shellcheck disable=SC2016 # the text of the workflow, matched as written
  for line in \
    '      pin: ${{ steps.classify.outputs.pin }}' \
    '            bash scripts/ci/changed-pin.sh < "$RUNNER_TEMP/changed-files" >> "$GITHUB_OUTPUT"' \
    "            echo 'pin=true' >> \"\$GITHUB_OUTPUT\"" \
    "            echo 'pin=false' >> \"\$GITHUB_OUTPUT\""; do
    block_has "$changes" -x -F -e "$line" ||
      fail "the job changes of the matrix lacks the line: $line"
  done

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
# E16 on the golden repo (decision of the DSI of 2026-12-03, T014). Since
# 2026-12-09 it runs on a full run only (the night, on demand, or a pull
# request labelled ci:full); the ruleset still requires it, so that a red run
# blocks a pull request labelled ci:full (tests/ci/pr-light-test.sh). S45-2
# still holds there: a failed job changes gives no answer, and must not skip
# it: only the answer code=false does.
readonly GCP_GUARD="    if: \${{ !cancelled() && ($FULL_RUN) && needs.changes.outputs.code != 'false' }}"
block_has "$(job_block "$golden_workflow" gcp-on-kind)" -x -F -e "$GCP_GUARD" ||
  fail "gcp-on-kind is skipped on a full run when the job changes fails (S45-2), or runs on a light run"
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
