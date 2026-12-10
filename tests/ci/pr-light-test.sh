#!/usr/bin/env bash
# Tests of the split of the CI between a pull request and the night (decision
# of Lucas of 2026-12-09: quick tests while working, the whole run at night),
# with no network and no container engine:
# - every job of ci.yml, secrets.yml, golden-saas-b2b.yml and
#   blueprint-matrix.yml is either a job of a pull request or a job of the
#   night, in the tables below: a new job fails this test until it is placed;
# - a job of the night keeps the pull_request trigger of its workflow and
#   carries a job-level if: whose conjunct FULL_RUN (below) skips it on a
#   pull request without the label ci:full (decision of Lucas of 2026-12-09).
#   This test reads each if: with the terms it knows and plays it on pull
#   requests without a label, with ci:full, with another label, at night and
#   on demand: the job runs on a full run alone. A skipped job counts as
#   passed for a required check that still names it: "A job that is skipped
#   will report its status as "Success". It will not prevent a pull request
#   from merging, even if it is a required check"
#   (https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-jobs-with-conditions,
#   read on 2026-12-09). Its workflow runs on schedule, on workflow_dispatch,
#   and on the labeled event of a pull request, so that the label starts a run;
# - a job of a pull request never reads github.event_name in its if:, runs in
#   each of those cases when code changed, and waits for a job of the night
#   only with always();
# - the verdict of the matrix requires its 21 jobs on the same full runs as
#   the jobs of the night: its CI_FULL is FULL_RUN;
# - the ruleset of main requires the checks listed below, exactly: those of a
#   pull request, and the four jobs of the night that stand for a check,
#   e2e-lite, e2e-standard, gcp-on-kind and scan-images-arm64. Skipped on a
#   light run, they report "Success" there; on a full run, a red one blocks
#   the merge of a pull request labelled ci:full, the pin or a security fix
#   (verdict of [SECU] of 2026-12-09, M1). No part of a matrix, and no other
#   job of the night, is required;
# - the security updates of Renovate carry the label ci:full
#   (vulnerabilityAlerts.labels of renovate.json), so that their pull request
#   plays the whole matrix, as principle VI asks (verdict of [SECU] of
#   2026-12-09, M2);
# - the job pre-commit of ci.yml skips the hooks cli-tests and blueprint-tests,
#   exactly those two, because the job cli runs their pytest on every pull
#   request: the folders of their entry are among those of the job cli, which
#   covers tests/cli, tests/spec, tests/blueprint and tests/matrix, and
#   installs conftest before, as the job pre-commit does, so that the tests
#   that need it do not skip (F3).
#
# Usage: bash tests/ci/pr-light-test.sh
set -euo pipefail

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(CDPATH='' cd -- "$here/../.." && pwd)"
workflows="$root/.github/workflows"
ruleset="$root/.github/rulesets/main.json"
hooks="$root/.pre-commit-config.yaml"

# A full run: the night, a run on demand, or a pull request that carries the
# label ci:full. contains() reads the labels of the pull request; the label
# of a labeled event is read too, since GitHub does not document whether the
# labels of that event already hold it (webhook payloads, read on
# 2026-12-09). "&&" and "||" have no documented precedence, so the term is
# put in parentheses when it is one conjunct among others.
readonly FULL_RUN="github.event_name != 'pull_request' || contains(github.event.pull_request.labels.*.name, 'ci:full') || github.event.label.name == 'ci:full'"
readonly LABEL="ci:full"
# The pull_request trigger of a workflow with jobs of the night: the default
# activity types, "opened, synchronize, or reopened"
# (https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows,
# read on 2026-12-09), and labeled.
readonly PULL_REQUEST_TYPES="    types: [opened, synchronize, reopened, labeled]"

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

# The jobs of a full run alone: the night, on demand, ci:full.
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

# The runs on which each if: is played: "<event>|<labels, comma separated>|
# <full: 1 or 0>". The job changes answers code=true in every one: code
# changed on the pull requests, and it always answers so outside them.
# contains() "is not case sensitive"
# (https://docs.github.com/en/actions/reference/workflows-and-actions/expressions,
# read on 2026-12-09), hence CI:FULL.
readonly RUNS="pull_request||0
pull_request|ci:full|1
pull_request|CI:FULL|1
pull_request|dependencies|0
pull_request|ci:fullish|0
pull_request|ci|0
pull_request|dependencies,ci:full|1
schedule||1
workflow_dispatch||1"

# The required checks of main, sorted.
readonly REQUIRED_CHECKS="blueprint-matrix
cli
e2e-lite
e2e-standard
envoy-render
gcp-on-kind
golden-render
pre-commit
scan-images
scan-images-arm64
secrets (full history)
static
unit"

# The jobs of the night that the ruleset requires, by name.
readonly NIGHT_REQUIRED="e2e-lite
e2e-standard
gcp-on-kind
scan-images-arm64"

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

# terms_of CONDITION: the conjuncts of an if:, one per line; FULL_RUN alone is
# the one term "(FULL_RUN)".
terms_of() {
  if [ "$1" = "$FULL_RUN" ]; then
    printf '(%s)\n' "$FULL_RUN"
  else
    conjuncts "$1"
  fi
}

# term_holds TERM EVENT LABELS: 0 when TERM holds on that run, where code
# changed and nothing is cancelled; 1 when it does not; 2 when this test does
# not know TERM, a term with || outside parentheses included.
term_holds() {
  local labels
  case "$1" in
    "always()" | "!cancelled()" | "needs.changes.outputs.code == 'true'" | "needs.changes.outputs.code != 'false'")
      return 0
      ;;
    "($FULL_RUN)")
      [ "$2" = pull_request ] || return 0
      labels=",$(tr '[:upper:]' '[:lower:]' <<<"$3"),"
      [[ $labels == *",$LABEL,"* ]] || return 1
      return 0
      ;;
    *) return 2 ;;
  esac
}

# job_runs CONDITION EVENT LABELS: prints 1 when the if: holds on that run, 0
# when it does not, or "unknown: <term>". No if: holds everywhere.
job_runs() {
  local term status result=1
  if [ -z "$1" ]; then
    echo 1
    return 0
  fi
  while IFS= read -r term; do
    status=0
    term_holds "$term" "$2" "$3" || status=$?
    case "$status" in
      0) ;;
      1) result=0 ;;
      *)
        echo "unknown: $term"
        return 0
        ;;
    esac
  done < <(terms_of "$1")
  echo "$result"
}

# check_runs FILE ID CONDITION NIGHT: plays the if: of a job on each run of
# RUNS; a job of the night (NIGHT=1) runs on a full run alone, any other job
# on every run.
check_runs() {
  local file="$1" id="$2" condition="$3" night="$4" event labels full got expected
  while IFS='|' read -r event labels full; do
    got="$(job_runs "$condition" "$event" "$labels")"
    case "$got" in
      unknown:*)
        fail "$file: the if: of the job $id holds '${got#unknown: }', which this test does not read"
        return 0
        ;;
    esac
    expected=1
    [ "$night" -eq 0 ] || expected="$full"
    if [ "$got" != "$expected" ]; then
      if [ "$expected" = 1 ]; then
        fail "$file: the job $id skips on $event with the labels '$labels', where it must run"
      else
        fail "$file: the job $id runs on $event with the labels '$labels', a light run that must skip it"
      fi
    fi
  done <<<"$RUNS"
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
    types="$(awk '$0 == "  pull_request:" { getline; print; exit }' <<<"$on")"
    [ "$types" = "$PULL_REQUEST_TYPES" ] ||
      fail "$file: its pull_request trigger is '$types', expected '$PULL_REQUEST_TYPES': the label $LABEL would start no run"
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
  check_runs "$file" "$id" "$condition" 1
  if [[ $condition == *needs.changes.* ]] && ! job_needs "$block" | grep -q -x -e changes; then
    fail "$file: the job $id reads needs.changes but does not need changes"
  fi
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
  if [[ $condition == *github.event* ]]; then
    fail "$file: the job $id of a pull request reads the event in its if: $condition"
  fi
  check_runs "$file" "$id" "$condition" 0
  terms="$(terms_of "$condition")"
  while IFS= read -r needed; do
    [ -n "$needed" ] || continue
    is_listed "$NIGHT_JOBS" "$file" "$needed" || continue
    grep -q -x -F -e 'always()' <<<"$terms" ||
      fail "$file: the job $id waits for $needed, a job of the night, without always(): it would skip on a light run"
  done < <(job_needs "$block")
done <<<"$PULL_REQUEST_JOBS"

# --- the verdict of the matrix ------------------------------------------------------

# The verdict requires the 21 jobs of the matrix exactly on the runs where its
# jobs of the night run: both of its steps get FULL_RUN as CI_FULL, through
# env:, and give "$CI_FULL" to the scripts. No expression of the event sits
# in a run: script, where a label name would be pasted into the shell.
verdict="$(job_block "$workflows/blueprint-matrix.yml" blueprint-matrix)"
count="$(grep -c -x -F -e "          CI_FULL: \${{ $FULL_RUN }}" <<<"$verdict" || true)"
[ "$count" -eq 2 ] ||
  fail "blueprint-matrix.yml: the verdict sets CI_FULL to the full run of the jobs of the night in $count step(s), expected 2"
others="$(grep -c -E -e '^ +CI_FULL:' <<<"$verdict" || true)"
[ "$others" -eq 2 ] || fail "blueprint-matrix.yml: the verdict sets CI_FULL $others times, expected 2"
# shellcheck disable=SC2016 # the text of the workflow, matched as written
for call in 'bash scripts/ci/matrix-verdict.sh "$CI_FULL"' 'bash scripts/ci/matrix-jobs.sh "$CI_FULL"'; do
  block_has "$verdict" -F -e "$call" ||
    fail "blueprint-matrix.yml: the verdict does not call: $call"
done
for file in golden-saas-b2b.yml blueprint-matrix.yml; do
  # shellcheck disable=SC2016 # the text of the workflow, matched as written
  pasted="$(awk '
    /^ +run: / { inside = 1; indent = match($0, /[^ ]/); if ($0 ~ /\$\{\{ *github\.event/) print; next }
    inside && /^ *$/ { next }
    inside { if (match($0, /[^ ]/) <= indent) inside = 0; else if ($0 ~ /\$\{\{ *github\.event/) print }
  ' "$workflows/$file")"
  [ -z "$pasted" ] || fail "$file pastes a field of the event into a run: script: $pasted"
done

# --- the ruleset --------------------------------------------------------------------

required="$(sed -n -E 's/^ *"context": "(.*)",?$/\1/p' "$ruleset" | LC_ALL=C sort)"
[ "$required" = "$REQUIRED_CHECKS" ] ||
  fail "the ruleset of main requires '$(tr '\n' ',' <<<"$required")', expected '$(tr '\n' ',' <<<"$REQUIRED_CHECKS")'"
while IFS= read -r context; do
  [ -n "$context" ] || continue
  grep -q -x -F -e "$context" <<<"$pull_request_names"$'\n'"$NIGHT_REQUIRED" ||
    fail "the ruleset of main requires $context, which is neither a job of a pull request nor one of the jobs of the night that stand for a check"
done <<<"$required"
# Each job of the night that stands for a check is required: on a full run, a
# red one must block the merge. Skipped on a light run, it reports "Success"
# (control-jobs-with-conditions, quoted at the top). Any other job of the
# night, a part above all, is not: its aggregate stands for it.
while IFS= read -r name; do
  [ -n "$name" ] || continue
  if grep -q -x -F -e "$name" <<<"$NIGHT_REQUIRED"; then
    grep -q -x -F -e "$name" <<<"$required" ||
      fail "the ruleset of main does not require $name: on a pull request labelled $LABEL, a red $name would not block the merge"
  elif grep -q -x -F -e "$name" <<<"$required"; then
    fail "the ruleset of main requires $name, a job of the night that no check stands for"
  fi
done <<<"$night_names"
while IFS= read -r name; do
  grep -q -x -F -e "$name" <<<"$night_names" ||
    fail "$name is not the name of a job of the night, yet this test requires it as one"
done <<<"$NIGHT_REQUIRED"

# --- the security updates of Renovate -----------------------------------------------

# vulnerabilityAlerts "customize vulnerability-fix PRs", and its example sets
# labels (https://docs.renovatebot.com/configuration-options/, read on
# 2026-12-09). The fixes that osv.dev raises get the same settings: the rule
# that Renovate builds for them forces packageFileConfig.vulnerabilityAlerts
# (lib/workers/repository/process/vulnerabilities.ts, branch main, read on
# 2026-12-09).
renovate="$root/renovate.json"
if ! command -v jq >/dev/null 2>&1; then
  fail "jq is not on the PATH: the labels of the security updates of renovate.json cannot be read"
elif ! jq -e --arg label "$LABEL" '.vulnerabilityAlerts.labels | index($label) != null' "$renovate" >/dev/null 2>&1; then
  fail "renovate.json: vulnerabilityAlerts.labels does not hold $LABEL: a security update taken without the 7 days would merge on a light run (principle VI)"
fi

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

# conftest on the PATH of the job cli, before its pytest, from the installer
# of the golden repo as in the job pre-commit: without it, the tests of the
# scan in tests/blueprint skip without a word (F3).
# shellcheck disable=SC2016 # the text of the workflow, matched as written
install_line='bash golden/saas-b2b/tests/tools/install.sh "$RUNNER_TEMP/tools" conftest'
# shellcheck disable=SC2016 # the text of the workflow, matched as written
path_line='echo "$RUNNER_TEMP/tools" >> "$GITHUB_PATH"'
install_at="$(grep -n -x -F -e "          $install_line" <<<"$cli" | head -n 1 | cut -d: -f1 || true)"
pytest_at="$(grep -n -F -e "$pytest_line" <<<"$cli" | head -n 1 | cut -d: -f1 || true)"
if [ -z "$install_at" ]; then
  fail "ci.yml: the job cli does not install conftest ($install_line): the tests of the scan in tests/blueprint skip there"
elif [ -z "$pytest_at" ] || [ "$install_at" -gt "$pytest_at" ]; then
  fail "ci.yml: the job cli installs conftest after its pytest"
fi
block_has "$cli" -x -F -e "          $path_line" ||
  fail "ci.yml: the job cli does not put the tools it installs on the PATH ($path_line)"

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
