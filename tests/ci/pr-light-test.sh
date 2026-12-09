#!/usr/bin/env bash
# Tests of the split of the CI between a pull request and the night (decision
# of Lucas of 2026-12-09: quick tests while working, the whole run at night),
# with no network and no container engine:
# - every job of ci.yml, secrets.yml, golden-saas-b2b.yml and
#   blueprint-matrix.yml is either a job of a pull request or a job of the
#   night, in the tables below: a new job fails this test until it is placed;
# - a job of the night keeps the pull_request trigger of its workflow and
#   carries a job-level if: whose conjunct github.event_name != 'pull_request'
#   skips it on a pull request, with no ||, and whose other conjuncts hold at
#   night, where the job changes answers code=true. A skipped job counts as
#   passed for a required check that still names it: "A job that is skipped
#   will report its status as "Success". It will not prevent a pull request
#   from merging, even if it is a required check"
#   (https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-jobs-with-conditions,
#   read on 2026-12-09). Its workflow runs on schedule and on workflow_dispatch;
# - a job of a pull request never reads github.event_name in its if:, holds
#   when code changed, and waits for a job of the night only with always();
# - the ruleset of main requires the checks of a pull request listed below,
#   exactly, and no job of the night: skipped on every pull request, such a
#   check would pass without proving anything;
# - the job pre-commit of ci.yml skips the hooks cli-tests and blueprint-tests,
#   exactly those two, because the job cli runs their pytest on every pull
#   request: the folders of their entry are among those of the job cli, which
#   covers tests/cli, tests/spec, tests/blueprint and tests/matrix.
#
# Usage: bash tests/ci/pr-light-test.sh
set -euo pipefail

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(CDPATH='' cd -- "$here/../.." && pwd)"
workflows="$root/.github/workflows"
ruleset="$root/.github/rulesets/main.json"
hooks="$root/.pre-commit-config.yaml"

readonly NIGHT_CONDITION="github.event_name != 'pull_request'"

# "<workflow> <job id>": the jobs that run on every pull request.
readonly PULL_REQUEST_JOBS="ci.yml pre-commit
ci.yml cli
ci.yml golden-render
secrets.yml secrets
golden-saas-b2b.yml changes
golden-saas-b2b.yml static
golden-saas-b2b.yml unit
golden-saas-b2b.yml scan-images
golden-saas-b2b.yml export
golden-saas-b2b.yml envoy-render
blueprint-matrix.yml changes
blueprint-matrix.yml static
blueprint-matrix.yml ci
blueprint-matrix.yml blueprint-matrix"

# The jobs that run at night and on demand only.
readonly NIGHT_JOBS="golden-saas-b2b.yml e2e-lite-part
golden-saas-b2b.yml e2e-lite
golden-saas-b2b.yml e2e-standard-part
golden-saas-b2b.yml e2e-standard
golden-saas-b2b.yml offline-lite
golden-saas-b2b.yml offline-standard
golden-saas-b2b.yml gcp-on-kind
golden-saas-b2b.yml scan-images-arm64
blueprint-matrix.yml boot
blueprint-matrix.yml update
blueprint-matrix.yml trial"

# The conjuncts that hold at night: the job changes answers code=true outside
# a pull request, and a run that nobody cancels is not cancelled.
readonly TRUE_AT_NIGHT="always()
!cancelled()
needs.changes.outputs.code == 'true'
needs.changes.outputs.code != 'false'"

# The conjuncts that a job of a pull request may carry: it runs when code
# changed, and a verdict runs whatever happens to its parts.
readonly TRUE_ON_A_PULL_REQUEST="always()
needs.changes.outputs.code == 'true'"

# The required checks of main, sorted.
readonly REQUIRED_CHECKS="blueprint-matrix
cli
envoy-render
golden-render
pre-commit
scan-images
secrets (full history)
static
unit"

# The hooks that the job pre-commit skips, sorted, and the folders of tests
# that the job cli must run.
readonly SKIPPED_HOOKS="blueprint-tests
cli-tests"
readonly CLI_FOLDERS="tests/cli tests/spec tests/blueprint tests/matrix"

failures=0
fail() {
  failures=$((failures + 1))
  printf 'FAIL: %s\n' "$1"
}

# block_has BLOCK GREP-ARGS...: grep -q over a text, without a pipe that grep -q
# could close early under pipefail.
block_has() {
  local text="$1"
  shift
  grep -q "$@" <<<"$text"
}

# job_ids FILE: the ids of the jobs of a workflow, one per line.
job_ids() {
  awk '
    /^jobs:/ { inside = 1; next }
    inside && /^[^ #]/ { exit }
    inside && /^  [A-Za-z0-9_-]+:[ ]*$/ { sub(/^  /, ""); sub(/:[ ]*$/, ""); print }
  ' "$1"
}

# job_block FILE ID: the lines of the job ID, up to the next job.
job_block() {
  awk -v head="  $2:" '
    $0 == head { inside = 1; next }
    inside && /^  [A-Za-z0-9_-]+:/ { exit }
    inside && /^[^ #]/ { exit }
    inside { print }
  ' "$1"
}

# on_block FILE: the lines of the on: key of a workflow.
on_block() {
  awk '/^on:/ { inside = 1; next } inside && /^[^ #]/ { exit } inside { print }' "$1"
}

# job_condition BLOCK: the expression of the job-level if:, without ${{ }}.
job_condition() {
  local condition
  condition="$(sed -n -E 's/^    if: (.*)$/\1/p' <<<"$1" | head -n 1)"
  condition="${condition#\$\{\{ }"
  condition="${condition% \}\}}"
  printf '%s' "$condition"
}

# conjuncts EXPRESSION: the terms joined by &&, one per line.
conjuncts() {
  local rest="$1"
  while [[ $rest == *" && "* ]]; do
    printf '%s\n' "${rest%% && *}"
    rest="${rest#* && }"
  done
  printf '%s\n' "$rest"
}

# job_needs BLOCK: the jobs that a job needs, one per line, from "needs: a",
# "needs: [a, b]" or a list under needs:.
job_needs() {
  awk '
    /^    needs:/ {
      line = $0
      sub(/^    needs:[ ]*/, "", line)
      if (line != "") {
        gsub(/[][ ]/, "", line)
        n = split(line, items, ",")
        for (i = 1; i <= n; i++) print items[i]
        exit
      }
      list = 1
      next
    }
    list && /^      - / { sub(/^      - /, ""); print; next }
    list { exit }
  ' <<<"$1"
}

# job_name BLOCK: the name: of a job.
job_name() {
  sed -n -E 's/^    name: (.*)$/\1/p' <<<"$1" | head -n 1
}

# is_listed TABLE FILE ID: whether "FILE ID" is a line of TABLE.
is_listed() {
  grep -q -x -F -e "$2 $3" <<<"$1"
}

# --- every job is placed ------------------------------------------------------------

files="$(awk '{ print $1 }' <<<"$PULL_REQUEST_JOBS"$'\n'"$NIGHT_JOBS" | sort -u)"
while IFS= read -r file; do
  path="$workflows/$file"
  if [ ! -f "$path" ]; then
    fail "$file is missing"
    continue
  fi
  on="$(on_block "$path")"
  block_has "$on" -x -e '  pull_request:' ||
    fail "$file does not run on pull_request: its required checks would stay pending"
  ids="$(job_ids "$path")"
  while IFS= read -r id; do
    [ -n "$id" ] || continue
    in_pr=0
    in_night=0
    ! is_listed "$PULL_REQUEST_JOBS" "$file" "$id" || in_pr=1
    ! is_listed "$NIGHT_JOBS" "$file" "$id" || in_night=1
    [ $((in_pr + in_night)) -eq 1 ] ||
      fail "$file: the job $id is neither a job of a pull request nor a job of the night in this test: place it"
  done <<<"$ids"
  while read -r listed id; do
    [ "$listed" = "$file" ] || continue
    grep -q -x -F -e "$id" <<<"$ids" || fail "$file has no job $id"
  done <<<"$PULL_REQUEST_JOBS"$'\n'"$NIGHT_JOBS"
  if grep -q -E -e "^$file " <<<"$NIGHT_JOBS"; then
    block_has "$on" -x -e '  schedule:' ||
      fail "$file has jobs of the night but does not run on schedule"
    block_has "$on" -x -e '  workflow_dispatch:' ||
      fail "$file has jobs of the night but cannot run on demand (workflow_dispatch)"
  fi
done <<<"$files"

# --- the jobs of the night ----------------------------------------------------------

night_names=""
while read -r file id; do
  path="$workflows/$file"
  [ -f "$path" ] || continue
  block="$(job_block "$path" "$id")"
  [ -n "$block" ] || continue
  name="$(job_name "$block")"
  night_names+="${name%% (*}"$'\n'
  condition="$(job_condition "$block")"
  if [ -z "$condition" ]; then
    fail "$file: the job $id of the night has no if: it runs on every pull request"
    continue
  fi
  if [[ $condition == *"||"* ]]; then
    fail "$file: the if: of the job $id holds ||: $NIGHT_CONDITION no longer skips it on every pull request"
    continue
  fi
  terms="$(conjuncts "$condition")"
  grep -q -x -F -e "$NIGHT_CONDITION" <<<"$terms" ||
    fail "$file: the job $id is not skipped on a pull request: its if: lacks the conjunct $NIGHT_CONDITION"
  while IFS= read -r term; do
    [ "$term" != "$NIGHT_CONDITION" ] || continue
    grep -q -x -F -e "$term" <<<"$TRUE_AT_NIGHT" ||
      fail "$file: the job $id may not run at night: its if: holds '$term'"
    case "$term" in
      needs.changes.*)
        job_needs "$block" | grep -q -x -e changes ||
          fail "$file: the job $id reads needs.changes but does not need changes"
        ;;
    esac
  done <<<"$terms"
done <<<"$NIGHT_JOBS"

# The job changes answers code=true outside a pull request, which the
# conjuncts on needs.changes above rely on.
for file in golden-saas-b2b.yml blueprint-matrix.yml; do
  changes="$(job_block "$workflows/$file" changes)"
  # shellcheck disable=SC2016 # the text of the workflow, matched as written
  block_has "$changes" -F -e 'if [ "$EVENT" = pull_request ] &&' ||
    fail "$file: the job changes reads the diff on another event than pull_request"
  # shellcheck disable=SC2016 # the text of the workflow, matched as written
  block_has "$changes" -F -e "echo 'code=true' >> \"\$GITHUB_OUTPUT\"" ||
    fail "$file: the job changes does not answer code=true outside a pull request: the jobs of the night would skip"
done

# --- the jobs of a pull request -----------------------------------------------------

pull_request_names=""
while read -r file id; do
  path="$workflows/$file"
  [ -f "$path" ] || continue
  block="$(job_block "$path" "$id")"
  [ -n "$block" ] || continue
  pull_request_names+="$(job_name "$block")"$'\n'
  condition="$(job_condition "$block")"
  [ -n "$condition" ] || continue
  if [[ $condition == *github.event_name* ]]; then
    fail "$file: the job $id of a pull request reads github.event_name in its if: $condition"
  fi
  if [[ $condition == *"||"* ]]; then
    fail "$file: the if: of the job $id holds ||, which this test does not read: $condition"
    continue
  fi
  terms="$(conjuncts "$condition")"
  while IFS= read -r term; do
    grep -q -x -F -e "$term" <<<"$TRUE_ON_A_PULL_REQUEST" ||
      fail "$file: the job $id may skip on a pull request of code: its if: holds '$term'"
  done <<<"$terms"
  while IFS= read -r needed; do
    [ -n "$needed" ] || continue
    is_listed "$NIGHT_JOBS" "$file" "$needed" || continue
    grep -q -x -F -e 'always()' <<<"$terms" ||
      fail "$file: the job $id waits for $needed, a job of the night, without always(): it would skip on every pull request"
  done < <(job_needs "$block")
done <<<"$PULL_REQUEST_JOBS"

# --- the ruleset --------------------------------------------------------------------

required="$(sed -n -E 's/^ *"context": "(.*)",?$/\1/p' "$ruleset" | LC_ALL=C sort)"
[ "$required" = "$REQUIRED_CHECKS" ] ||
  fail "the ruleset of main requires '$(tr '\n' ',' <<<"$required")', expected '$(tr '\n' ',' <<<"$REQUIRED_CHECKS")'"
while IFS= read -r context; do
  [ -n "$context" ] || continue
  if grep -q -x -F -e "$context" <<<"$night_names"; then
    fail "the ruleset of main requires $context, a job of the night: skipped on every pull request, it would pass without proving anything"
  elif ! grep -q -x -F -e "$context" <<<"$pull_request_names"; then
    fail "the ruleset of main requires $context, which is not the name of a job of a pull request"
  fi
done <<<"$required"

# --- one pytest per pull request ----------------------------------------------------

ci="$workflows/ci.yml"
pre_commit="$(job_block "$ci" pre-commit)"
hook_step="$(awk '
  /^      - name: Run every hook on every file$/ { inside = 1; print; next }
  inside && /^      - / { exit }
  inside { print }
' <<<"$pre_commit")"
if [ -z "$hook_step" ]; then
  fail "ci.yml: the job pre-commit has no step 'Run every hook on every file'"
else
  skip="$(sed -n -E 's/^          SKIP: (.*)$/\1/p' <<<"$hook_step")"
  skipped="$(tr ',' '\n' <<<"$skip" | tr -d ' "' | sed '/^$/d' | LC_ALL=C sort)"
  [ "$skipped" = "$SKIPPED_HOOKS" ] ||
    fail "ci.yml: the hooks of the job pre-commit skip '$(tr '\n' ',' <<<"$skipped")', expected exactly $(tr '\n' ',' <<<"$SKIPPED_HOOKS") in the env: of the step that runs them"
  block_has "$hook_step" -F -e 'run --all-files' ||
    fail "ci.yml: the step 'Run every hook on every file' does not run the hooks on every file"
fi
count="$(grep -c -E -e '^[[:space:]]+SKIP:' "$ci" || true)"
[ "$count" -eq 1 ] || fail "ci.yml sets SKIP $count times: once, on the step that runs every hook"

cli="$(job_block "$ci" cli)"
pytest_line="$(grep -E -e '-m pytest ' <<<"$cli" | grep -v -E -e ' -k | --ignore| --deselect' | head -n 1 || true)"
cli_folders=" $(grep -o -E -e 'tests/[A-Za-z0-9_]+' <<<"$pytest_line" | tr '\n' ' ')"
for folder in $CLI_FOLDERS; do
  [[ $cli_folders == *" $folder "* ]] ||
    fail "ci.yml: the job cli no longer runs pytest on $folder, whose hook the job pre-commit skips"
done

while IFS= read -r hook; do
  entry="$(awk -v head="      - id: $hook" '
    $0 == head { inside = 1; next }
    inside && /^      - id: / { exit }
    inside && /^        entry: / { sub(/^        entry: /, ""); print; exit }
  ' "$hooks")"
  if [ -z "$entry" ]; then
    fail ".pre-commit-config.yaml has no hook $hook with an entry: the job pre-commit skips a hook that does not exist"
    continue
  fi
  while IFS= read -r folder; do
    [ -n "$folder" ] || continue
    [[ $cli_folders == *" $folder "* ]] ||
      fail "the hook $hook runs pytest on $folder, which the job cli does not run: skipped in the job pre-commit, it runs nowhere in CI"
  done < <(grep -o -E -e 'tests/[A-Za-z0-9_]+' <<<"$entry" || true)
done <<<"$SKIPPED_HOOKS"

if [ "$failures" -gt 0 ]; then
  printf '%s failure(s).\n' "$failures"
  exit 1
fi
printf 'pr-light-test: all cases pass.\n'
