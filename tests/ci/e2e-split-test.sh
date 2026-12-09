#!/usr/bin/env bash
# Tests of the split of the job e2e-lite (tasks.md, ECI-1 and ECI-3), with no
# network and no container engine:
# - scripts/ci/changed-code.sh: which changed files let a pull request skip
#   the tests on kind (documentation alone, never the README that S18 reads);
# - scripts/ci/e2e-verdict.sh: the verdict of the jobs e2e-lite and
#   e2e-standard on the result of the parts; its messages name the check that
#   calls it (spec 003, T012), never another one;
# - the shape of the workflow and of the ruleset that the verdict relies on:
#   the aggregate job keeps its name and runs even when a part fails or is
#   skipped (research RS-17), on a full run only (the night, on demand, or a
#   pull request labelled ci:full), like its parts (decision of 2026-12-09,
#   tests/ci/pr-light-test.sh); the matrix lists the parts of
#   local/tests/e2e/run.sh, no part takes the name of the aggregate, and the
#   ruleset of main requires both aggregates, never a part: skipped on a light
#   run, an aggregate reports "Success", and on a full run it blocks.
#
# Usage: bash tests/ci/e2e-split-test.sh
set -euo pipefail

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(CDPATH='' cd -- "$here/../.." && pwd)"
changed_code="$root/scripts/ci/changed-code.sh"
verdict="$root/scripts/ci/e2e-verdict.sh"
workflow="$root/.github/workflows/golden-saas-b2b.yml"
ruleset="$root/.github/rulesets/main.json"
run_sh="$root/golden/saas-b2b/local/tests/e2e/run.sh"
# The condition of a full run, as tests/ci/pr-light-test.sh reads it, and the
# guard of the aggregates.
readonly FULL_RUN="github.event_name != 'pull_request' || contains(github.event.pull_request.labels.*.name, 'ci:full') || github.event.label.name == 'ci:full'"
readonly AGGREGATE_GUARD="    if: \${{ always() && ($FULL_RUN) }}"

failures=0
fail() {
  failures=$((failures + 1))
  printf 'FAIL: %s\n' "$1"
}

# expect_code NAME EXPECTED PATH...: the paths go in, one per line.
expect_code() {
  local name="$1" expected="$2" got
  shift 2
  if ! got="$(printf '%s\n' "$@" | bash "$changed_code" 2>&1)"; then
    fail "$name: the script failed: $got"
    return
  fi
  [ "$got" = "code=$expected" ] || fail "$name: expected code=$expected, got: $got"
}

# expect_verdict NAME EXPECTED CHANGES CODE PARTS: EXPECTED is ok or refused,
# for the check e2e-lite.
expect_verdict() {
  local name="$1" expected="$2" got status=0
  shift 2
  bash "$verdict" e2e-lite "$@" >/dev/null 2>&1 || status=$?
  if [ "$expected" = ok ] && [ "$status" -ne 0 ]; then
    fail "$name: refused, expected the verdict ok"
  elif [ "$expected" = refused ] && [ "$status" -eq 0 ]; then
    fail "$name: accepted, expected a refusal"
  fi
}

# --- changed files ---------------------------------------------------------------

expect_code "docs, specs and root markdown" false \
  docs/adr/ADR-017-ci.md specs/001-golden-repo-saas-b2b/tasks.md ROADMAP.md CLAUDE.md
expect_code "markdown inside the golden repo, but not its README" false \
  golden/saas-b2b/docs/guide.md
expect_code "the README that S18 reads" true golden/saas-b2b/README.md
expect_code "the README among documentation" true docs/vision.md golden/saas-b2b/README.md
expect_code "a source file" true golden/saas-b2b/src/Api/Program.cs
expect_code "documentation and a source file" true docs/vision.md golden/saas-b2b/src/Api/Program.cs
expect_code "the workflow itself" true .github/workflows/golden-saas-b2b.yml
expect_code "a script named like a document" true scripts/ci/notes.md.sh
expect_code "a Taskfile" true golden/saas-b2b/Taskfile.yml
expect_code "a test of the e2e suite" true golden/saas-b2b/local/tests/e2e/e01-up-from-scratch.sh
expect_code "markdown that the blueprint renders" true "blueprints/saas-b2b/.github/pull_request_template.md"
expect_code "the README of the blueprints folder, never rendered" false blueprints/README.md

# No path at all: the diff could not be read, so the tests run.
got="$(printf '' | bash "$changed_code" 2>&1)" || got="the script failed: $got"
[ "$got" = "code=true" ] || fail "no changed file: expected code=true, got: $got"

# --- verdict ---------------------------------------------------------------------

expect_verdict "every part passed" ok success true success
expect_verdict "a part failed" refused success true failure
expect_verdict "the parts were skipped though code changed" refused success true skipped
expect_verdict "the parts were cancelled" refused success true cancelled
expect_verdict "documentation alone, parts skipped" ok success false skipped
expect_verdict "documentation alone, yet parts ran" refused success false success
expect_verdict "the change check failed" refused failure "" skipped
expect_verdict "the change check failed, parts skipped" refused failure true skipped
expect_verdict "the change check was cancelled" refused cancelled "" skipped
expect_verdict "no answer of the change check" refused success "" skipped

# The messages name the check given as the first argument, and no other.
# expect_named CHECK CHANGES CODE PARTS: every line of the output starts with
# "CHECK: ", and none names the other check.
expect_named() {
  local check="$1" other got
  shift
  other=e2e-lite
  [ "$check" != e2e-lite ] || other=e2e-standard
  got="$(bash "$verdict" "$check" "$@" 2>&1)" || true
  if [ -z "$got" ]; then
    fail "$check $*: the verdict said nothing"
  elif grep -q -v -e "^$check: " <<<"$got"; then
    fail "$check $*: a line does not start with \"$check: \": $got"
  elif grep -q -F -e "$other" <<<"$got"; then
    fail "$check $*: the message names $other: $got"
  fi
}
for check in e2e-lite e2e-standard; do
  expect_named "$check" success true success
  expect_named "$check" success true failure
  expect_named "$check" success false skipped
  expect_named "$check" success false success
  expect_named "$check" failure "" skipped
  expect_named "$check" success maybe skipped
done
status=0
bash "$verdict" success true success >/dev/null 2>&1 || status=$?
[ "$status" -ne 0 ] || fail "the verdict accepted a call without the name of the check"

# --- workflow and ruleset --------------------------------------------------------

# job_block NAME: the lines of the job NAME in the workflow, up to the next job.
job_block() {
  awk -v head="  $1:" '
    $0 == head { inside = 1; next }
    inside && /^  [A-Za-z0-9_-]+:/ { exit }
    inside { print }
  ' "$workflow"
}

aggregate="$(job_block e2e-lite)"
part="$(job_block e2e-lite-part)"
changes="$(job_block changes)"

# block_has BLOCK GREP-ARGS...: grep -q over the text of a job, without a pipe
# that grep -q could close early under pipefail.
block_has() {
  local text="$1"
  shift
  grep -q "$@" <<<"$text"
}

if [ -z "$aggregate" ]; then
  fail "the workflow has no job e2e-lite"
else
  block_has "$aggregate" -x -e '    name: e2e-lite' ||
    fail "the job e2e-lite does not carry the name e2e-lite"
  block_has "$aggregate" -x -F -e "$AGGREGATE_GUARD" ||
    fail "the job e2e-lite has no if: always() on a full run alone: a failed or skipped part would skip it and leave the check pending (research RS-17), or it would judge parts skipped on a light run"
  block_has "$aggregate" -E '^    needs:.*e2e-lite-part' ||
    fail "the job e2e-lite does not need e2e-lite-part"
  block_has "$aggregate" -E '^    needs:.*changes' ||
    fail "the job e2e-lite does not need changes"
  # shellcheck disable=SC2016 # the text of the workflow, matched as written
  block_has "$aggregate" -F -e 'scripts/ci/e2e-verdict.sh e2e-lite "$CHANGES_RESULT"' ||
    fail "the job e2e-lite does not call scripts/ci/e2e-verdict.sh with its own name"
fi

# e2e-standard calls the same verdict under its own name, so that a failure of
# the standard parts is never reported as one of e2e-lite.
standard="$(job_block e2e-standard)"
if [ -z "$standard" ]; then
  fail "the workflow has no job e2e-standard"
else
  # shellcheck disable=SC2016 # the text of the workflow, matched as written
  block_has "$standard" -F -e 'scripts/ci/e2e-verdict.sh e2e-standard "$CHANGES_RESULT"' ||
    fail "the job e2e-standard does not call scripts/ci/e2e-verdict.sh with its own name"
  block_has "$standard" -x -F -e "$AGGREGATE_GUARD" ||
    fail "the job e2e-standard has no if: always() on a full run alone, as e2e-lite"
fi

if [ -z "$part" ]; then
  fail "the workflow has no job e2e-lite-part"
else
  block_has "$part" -x -e '      fail-fast: false' ||
    fail "e2e-lite-part has no fail-fast: false: one failed part would cancel the others and hide their result"
  block_has "$part" -F -e "if: needs.changes.outputs.code == 'true'" ||
    fail "e2e-lite-part does not wait for the verdict of the change check"
  # shellcheck disable=SC2016 # the text of the workflow, matched as written
  block_has "$part" -F -e 'E2E_PART: ${{ matrix.part }}' ||
    fail "e2e-lite-part does not give its part to run.sh through E2E_PART"
  if block_has "$part" -x -e '    name: e2e-lite'; then
    fail "a part carries the required name e2e-lite"
  fi
fi

if [ -z "$changes" ]; then
  fail "the workflow has no job changes"
else
  block_has "$changes" -F -e 'fetch-depth: 2' ||
    fail "the job changes does not fetch the two parents of the merge commit (fetch-depth: 2)"
  block_has "$changes" -F -e 'scripts/ci/changed-code.sh' ||
    fail "the job changes does not call scripts/ci/changed-code.sh"
fi

count="$(grep -c -x -e '    name: e2e-lite' "$workflow" || true)"
[ "$count" -eq 1 ] || fail "$count jobs carry the name e2e-lite; exactly one stands for the parts"

# The matrix lists exactly the parts of run.sh.
matrix="$(printf '%s\n' "$part" | sed -n -E 's/^ *part: \[([a-z, ]*)\] *$/\1/p' | tr -d ' ' | tr ',' '\n' | sort | tr '\n' ' ')"
declared="$(sed -n -E 's/^part_([a-z])=.*/\1/p' "$run_sh" | sort | tr '\n' ' ')"
if [ -z "$matrix" ]; then
  fail "e2e-lite-part has no matrix line of the form: part: [a, b]"
elif [ "$matrix" != "$declared" ]; then
  fail "the matrix of e2e-lite-part ($matrix) is not the list of the parts of run.sh ($declared)"
fi

# Required, though skipped on a pull request without ci:full since
# 2026-12-09: there it reports "Success", and on a full run a red one blocks
# the merge (verdict of [SECU] of 2026-12-09, M1).
for check in e2e-lite e2e-standard; do
  grep -q -F -e "\"context\": \"$check\"" "$ruleset" ||
    fail "the ruleset of main does not require $check: on a pull request labelled ci:full, a red $check would not block the merge"
done
if grep -q -F -e 'e2e-lite-part' "$ruleset"; then
  fail "the ruleset of main requires a part: a matrix job gets one context per part"
fi

if [ "$failures" -gt 0 ]; then
  printf '%s failure(s).\n' "$failures"
  exit 1
fi
printf 'e2e-split-test: all cases pass.\n'
