#!/usr/bin/env bash
# Tests of the shape of the workflow of the blueprint matrix (spec 003, T004;
# FR-001, FR-006; D24, research RS-04), with no network and no container
# engine. It reads .github/workflows/blueprint-matrix.yml, the composite action
# .github/actions/render-combination/action.yml and .github/workflows/ci.yml:
# - the workflow runs on every pull request, every night on main and on demand,
#   never on a push of main (lot 6), with no paths filter (a required check
#   whose workflow does not start stays pending) and without the edited event
#   of ci.yml;
# - a job changes tells code from documentation with scripts/ci/changed-code.sh;
# - one job per kind of part, whose strategy.matrix lists its combinations,
#   fail-fast off: matrix-static (<combination>) for the five combinations of
#   tests/matrix/test_matrix_combinations.py, each on its own example spec, and
#   for both-medium and gcp-large (STATIC_ONLY there, the load of the spec,
#   decision of 2026-12-09), which no other part runs;
# - every part waits for changes and skips on documentation alone, renders
#   through the composite action, reads the repository only and keeps no
#   credential in the checkout; matrix-boot, matrix-update and matrix-trial
#   also skip on a pull request without the label ci:full, and run at night,
#   on demand and with that label only (decision of 2026-12-09,
#   tests/ci/pr-light-test.sh);
# - every third-party action is pinned by a full SHA with its tag in a comment;
# - ci.yml no longer runs the matrix;
# - a part matrix-ci (<combination>) replays, on the render of each of the five
#   combinations, the CI of the generated project (spec 004, T002; RS-09; E29-6):
#   the job pre-commit of blueprints/saas-b2b/.github/workflows/ci.yml, the
#   only job of that file, with its env, its uv and its steps copied as they
#   are, and with no tool of the composite action on the PATH. A change of that
#   ci.yml fails this test until the copy follows it;
# - a part matrix-trial (<combination>) plays the path of the plugin with the
#   CLI alone on each of the five combinations (spec 004, T019): the script
#   scripts/ci/plugin-trial.sh, pre-commit at the version of the CI of a
#   render, a Git identity, and the durations in the summary of the job;
# - every workflow that runs on a pull request and not on a push also runs
#   every night and on demand (S45-3);
# - the list of jobs of scripts/ci/matrix-jobs.sh is the entries of the
#   matrices of the workflow (S45-1): all of them on a full run (the night,
#   on demand, ci:full), and on a light run those of the parts that do not
#   skip there.
#
# Usage: bash tests/ci/matrix-workflow-test.sh
set -euo pipefail

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(CDPATH='' cd -- "$here/../.." && pwd)"
workflow="$root/.github/workflows/blueprint-matrix.yml"
action="$root/.github/actions/render-combination/action.yml"
ci="$root/.github/workflows/ci.yml"
render_ci="$root/blueprints/saas-b2b/.github/workflows/ci.yml"
combinations="$root/tests/matrix/test_matrix_combinations.py"
readonly ACTION_USE="uses: ./.github/actions/render-combination"
readonly GUARD="if: needs.changes.outputs.code == 'true'"
# The guard of the parts of the night: they run on a full run alone (the
# night, on demand, or a pull request labelled ci:full), the condition that
# tests/ci/pr-light-test.sh plays.
readonly FULL_RUN="github.event_name != 'pull_request' || contains(github.event.pull_request.labels.*.name, 'ci:full') || github.event.label.name == 'ci:full'"
readonly NIGHT_GUARD="$GUARD && ($FULL_RUN)"
# The end of the name of a matrix job: each entry gets its combination there.
# shellcheck disable=SC2016 # the text of the workflow, matched as written
readonly EACH=' (${{ matrix.combination }})'
# shellcheck disable=SC2016 # the text of the workflow, matched as written
readonly COMBINATION_ENV='          COMBINATION: ${{ matrix.combination }}'
# The job of the CI of a render that the replay parts run (spec 004, T002),
# and the step that commits the render before, as the first push.
readonly CI_JOB="pre-commit"
readonly COMMIT_STEP="      - name: Commit the render, as the first push of the project"
# shellcheck disable=SC2016 # the text of the workflow, matched as written
readonly RENDER_DIRECTORY='        working-directory: ${{ runner.temp }}/render'
# The actions that a step of that job may use: the replay runs none of them.
# The checkout is the commit of the render, setup-uv is the one of the
# composite action (same SHA and version, checked below), and a cache changes
# the time of a run, not its result.
readonly CI_ACTIONS="actions/checkout@ astral-sh/setup-uv@ actions/cache@"

failures=0
fail() {
  failures=$((failures + 1))
  printf 'FAIL: %s\n' "$1"
}

finish() {
  if [ "$failures" -gt 0 ]; then
    printf '%s failure(s).\n' "$failures"
    exit 1
  fi
  printf 'matrix-workflow-test: all cases pass.\n'
  exit 0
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

# matrix_combinations BLOCK: the combinations of the matrix of a job, sorted,
# on one line, from "combination: [a, b]" or from include entries
# "- combination: a".
matrix_combinations() {
  sed -n -E -e 's/^        combination: \[(.*)\]$/\1/p' -e 's/^          - combination: ([a-z-]+)$/\1/p' <<<"$1" |
    tr ',' '\n' | tr -d ' ' | sed '/^$/d' | sort | tr '\n' ' '
}

# matrix_spec BLOCK COMBINATION: the spec of the include entry of COMBINATION.
matrix_spec() {
  awk -v head="          - combination: $2" '
    $0 == head { found = 1; next }
    found && /^            spec: / { sub(/^            spec: /, ""); print; exit }
    found && /^          - / { exit }
  ' <<<"$1"
}

# job_of_name FILE NAME: the id of the job whose name: is NAME, empty if none.
job_of_name() {
  local id
  while IFS= read -r id; do
    if block_has "$(job_block "$1" "$id")" -x -F -e "    name: $2"; then
      printf '%s\n' "$id"
      return 0
    fi
  done < <(job_ids "$1")
}

# --- files ----------------------------------------------------------------------

[ -f "$workflow" ] || fail "the workflow .github/workflows/blueprint-matrix.yml is missing (D24)"
[ -f "$action" ] || fail "the composite action .github/actions/render-combination/action.yml is missing"
if [ ! -f "$workflow" ] || [ ! -f "$action" ]; then
  finish
fi

# --- triggers --------------------------------------------------------------------

triggers="$(awk '/^on:/ { inside = 1; next } inside && /^[^ #]/ { exit } inside { print }' "$workflow")"
block_has "$triggers" -x -e '  pull_request:' ||
  fail "the workflow does not run on pull_request"
block_has "$triggers" -x -e '  schedule:' ||
  fail "the workflow does not run every night on main (schedule): the branches are not forced up to date"
block_has "$triggers" -x -e '  workflow_dispatch:' ||
  fail "the workflow cannot run on demand (workflow_dispatch)"
if block_has "$triggers" -x -e '  push:'; then
  fail "the workflow runs on a push of main, where its pull request already ran it (lot 6)"
fi
if grep -q -E '^[[:space:]]+(paths|paths-ignore):' "$workflow"; then
  fail "the workflow has a paths filter: a required check whose workflow does not start stays pending (RS-04)"
fi
if block_has "$triggers" -F -e 'edited'; then
  fail "the workflow runs on edited: a new title of the pull request would start the matrix again"
fi
grep -q -x -e 'permissions:' "$workflow" ||
  fail "the workflow has no top-level permissions"

# Every workflow that runs on a pull request and not on a push runs on main
# every night, at the time of this one, and on demand (lot 6, S45-3): no push
# of main runs it any more, and the branches are not forced up to date.
for file in "$root"/.github/workflows/*.yml; do
  on="$(awk '/^on:/ { inside = 1; next } inside && /^[^ #]/ { exit } inside { print }' "$file")"
  block_has "$on" -x -e '  pull_request:' || continue
  if block_has "$on" -x -e '  push:'; then
    continue
  fi
  block_has "$on" -x -F -e '    - cron: "41 2 * * *"' ||
    fail "$(basename "$file") runs on pull requests, not on a push, and not every night at 02:41 UTC (S45-3)"
  block_has "$on" -x -e '  workflow_dispatch:' ||
    fail "$(basename "$file") runs on pull requests, not on a push, and cannot run on demand (S45-3)"
done

# --- changes ---------------------------------------------------------------------

changes="$(job_block "$workflow" changes)"
if [ -z "$changes" ]; then
  fail "the workflow has no job changes"
else
  block_has "$changes" -x -e '    name: changes' ||
    fail "the job changes does not carry the name changes"
  block_has "$changes" -F -e 'fetch-depth: 2' ||
    fail "the job changes does not fetch the two parents of the merge commit (fetch-depth: 2)"
  block_has "$changes" -F -e 'scripts/ci/changed-code.sh' ||
    fail "the job changes does not call scripts/ci/changed-code.sh"
  # shellcheck disable=SC2016 # the text of the workflow, matched as written
  block_has "$changes" -F -e 'code: ${{ steps.classify.outputs.code }}' ||
    fail "the job changes does not give its code output to the parts"
fi

# --- every job -------------------------------------------------------------------

# Each job reads the repository only, and each checkout keeps no credential.
while IFS= read -r id; do
  block="$(job_block "$workflow" "$id")"
  block_has "$block" -x -e '    permissions:' ||
    fail "the job $id has no permissions of its own"
  block_has "$block" -x -e '      contents: read' ||
    fail "the job $id does not limit its token to contents: read"
  block_has "$block" -E -e '^    timeout-minutes: [0-9]+$' ||
    fail "the job $id has no timeout-minutes"
  checkouts="$(grep -c -E -e 'uses: actions/checkout@' <<<"$block" || true)"
  credentials="$(grep -c -x -e '          persist-credentials: false' <<<"$block" || true)"
  [ "$checkouts" -eq "$credentials" ] ||
    fail "the job $id has $checkouts checkout(s) and $credentials persist-credentials: false"
  if block_has "$block" -E -e '^    strategy:' && ! block_has "$block" -x -e '      fail-fast: false'; then
    fail "the job $id has a matrix without fail-fast: false: one failed combination would cancel the others and hide their result"
  fi
done < <(job_ids "$workflow")

# --- third-party actions ---------------------------------------------------------

# Every uses: of the workflow and of the action is local (./) or pinned by a full
# SHA with its tag in a comment.
while IFS= read -r line; do
  case "$line" in
    *'uses: ./'*) ;;
    *)
      [[ $line =~ uses:\ [A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+@[0-9a-f]{40}\ \#\ v[0-9] ]] ||
        fail "an action is not pinned by a full SHA with its tag in a comment: $line"
      ;;
  esac
done < <(grep -h -E -e '^[[:space:]-]*uses:' "$workflow" "$action")

# --- the composite action --------------------------------------------------------

grep -q -x -e "  using: composite" "$action" ||
  fail "the action render-combination is not a composite action"
runs="$(grep -c -E -e '^      run: ' "$action" || true)"
shells="$(grep -c -x -e '      shell: bash' "$action" || true)"
[ "$runs" -gt 0 ] && [ "$runs" -eq "$shells" ] ||
  fail "every run step of the composite action needs shell: bash ($runs run, $shells shell)"
for needed in 'apps/cli/requirements.lock' 'golden/saas-b2b/tests/tools/install.sh' \
  'scripts/ci/install-kind-kubectl.sh' '-m celian generate'; do
  grep -q -F -e "$needed" "$action" || fail "the composite action does not use $needed"
done

# --- the static parts ------------------------------------------------------------

# table_of NAME: the "<combination> <spec>" lines of the dict NAME of the file.
table_of() {
  awk -v head="$1 = {" '$0 == head { inside = 1; next } inside && /^}/ { exit } inside { print }' "$combinations" |
    sed -n -E 's/^    "([a-z-]+)": \("([a-z.-]+\.yaml)", .*/\1 \2/p'
}
table="$(table_of COMBINATIONS)"
[ "$(wc -l <<<"$table" | tr -d ' ')" -eq 5 ] ||
  fail "tests/matrix/test_matrix_combinations.py does not list five combinations: $table"
# The two renders of the static job alone (load medium and large, 2026-12-09):
# not combinations of targets and profile, so the other parts do not run them.
readonly STATIC_EXTRA="both-medium gcp-large "
static_table="$(table_of STATIC_ONLY)"
[ "$(awk '{ print $1 }' <<<"$static_table" | sort | tr '\n' ' ')" = "$STATIC_EXTRA" ] ||
  fail "tests/matrix/test_matrix_combinations.py: STATIC_ONLY lists '$(awk '{ print $1 }' <<<"$static_table" | tr '\n' ' ')', expected $STATIC_EXTRA"

# check_part NAME [GUARD]: the job named NAME exists once, waits for changes,
# skips on documentation alone (and, with NIGHT_GUARD, on every pull request)
# and renders through the composite action. Sets part_block to its lines,
# empty when there is no such job. Not called in a subshell: fail counts in
# this shell.
part_block=""
check_part() {
  local name="$1" guard="${2:-$GUARD}" id count
  part_block=""
  count="$(grep -c -x -F -e "    name: $name" "$workflow" || true)"
  [ "$count" -le 1 ] || fail "$count jobs carry the name $name"
  id="$(job_of_name "$workflow" "$name")"
  if [ -z "$id" ]; then
    fail "the workflow has no job named $name"
    return 0
  fi
  part_block="$(job_block "$workflow" "$id")"
  block_has "$part_block" -E -e '^    needs:( \[)? ?changes' -e '^      - changes$' ||
    fail "$name does not need the job changes"
  block_has "$part_block" -x -F -e "    $guard" ||
    fail "$name does not carry the guard: $guard"
  block_has "$part_block" -F -e "$ACTION_USE" ||
    fail "$name does not render through .github/actions/render-combination"
}

# The five combinations of the table, sorted on one line, as matrix_combinations
# prints them.
all_combinations="$(awk '{ print $1 }' <<<"$table" | sort | tr '\n' ' ')"

# check_specs KIND BLOCK [TABLE]: each include entry of the matrix of BLOCK
# renders the example spec of its combination in the table (the five
# combinations unless TABLE is given), and the job renders the spec of its entry.
check_specs() {
  local combination spec
  while read -r combination spec; do
    [ -n "$combination" ] || continue
    [ "$(matrix_spec "$2" "$combination")" = "$spec" ] ||
      fail "$1 ($combination) does not render $spec"
  done <<<"${3:-$table}"
  # shellcheck disable=SC2016 # the text of the workflow, matched as written
  block_has "$2" -x -F -e '          spec: ${{ matrix.spec }}' ||
    fail "$1 does not render the spec of its matrix entry (spec: \${{ matrix.spec }})"
}

check_part "matrix-static$EACH"
block="$part_block"
if [ -n "$block" ]; then
  static_combinations="$(printf '%s %s' "$all_combinations" "$STATIC_EXTRA" | tr ' ' '\n' | sed '/^$/d' | sort | tr '\n' ' ')"
  [ "$(matrix_combinations "$block")" = "$static_combinations" ] ||
    fail "matrix-static runs '$(matrix_combinations "$block")', expected the five combinations and the two of the static job alone: $static_combinations"
  check_specs matrix-static "$block" "$table"$'\n'"$static_table"
  block_has "$block" -F -e 'bash tests/run-static.sh' ||
    fail "matrix-static does not run tests/run-static.sh on the render"
  block_has "$block" -x -F -e "$COMBINATION_ENV" ||
    fail "matrix-static does not give its combination to a step (COMBINATION)"
  # shellcheck disable=SC2016 # the text of the workflow, matched as written
  block_has "$block" -F -e '-k "$COMBINATION and not path_tests"' ||
    fail "matrix-static does not run the matrix tests of its combination"
fi

# --- the boot parts --------------------------------------------------------------

# A short start on kind for local-lite, local-standard and both-lite (FR-002,
# research RS-01), and for no other combination: one cluster per job, since the
# ports of the gateway are fixed. The example spec of each is <combination>.yaml.
readonly BOOT_COMBINATIONS="both-lite local-lite local-standard "
check_part "matrix-boot$EACH" "$NIGHT_GUARD"
block="$part_block"
if [ -n "$block" ]; then
  [ "$(matrix_combinations "$block")" = "$BOOT_COMBINATIONS" ] ||
    fail "matrix-boot runs '$(matrix_combinations "$block")', expected $BOOT_COMBINATIONS(FR-002)"
  for combination in $BOOT_COMBINATIONS; do
    [ "$(awk -v name="$combination" '$1 == name { print $2 }' <<<"$table")" = "$combination.yaml" ] ||
      fail "matrix-boot ($combination) renders $combination.yaml, which is not its spec in the table"
  done
  # shellcheck disable=SC2016 # the text of the workflow, matched as written
  block_has "$block" -x -F -e '          spec: ${{ matrix.combination }}.yaml' ||
    fail "matrix-boot does not render the spec of its combination"
  block_has "$block" -x -F -e "          tools: task" ||
    fail "matrix-boot does not install Task through the composite action (tools: task)"
  block_has "$block" -x -F -e "$COMBINATION_ENV" ||
    fail "matrix-boot does not give its combination to a step (COMBINATION)"
  # shellcheck disable=SC2016 # the text of the workflow, matched as written
  block_has "$block" -F -e 'bash scripts/ci/boot-render.sh "$RUNNER_TEMP/render" "$COMBINATION"' ||
    fail "matrix-boot does not start its render with scripts/ci/boot-render.sh"
  if block_has "$block" -F -e 'PROFILE'; then
    fail "matrix-boot sets PROFILE: the render chooses its own profile (D23)"
  fi
fi

# --- the update trial --------------------------------------------------------------

# One part replays an update from N to N+1 (FR-010, research RS-06). It needs
# the whole history: N and HEAD^1 must be in the clone that Copier reproduces,
# and a shallow clone skews the version that refuses a downgrade.
check_part "matrix-update" "$NIGHT_GUARD"
block="$part_block"
if [ -n "$block" ]; then
  block_has "$block" -x -F -e '          fetch-depth: 0' ||
    fail "matrix-update does not fetch the whole history (fetch-depth: 0, research RS-06)"
  block_has "$block" -x -F -e '          spec: ""' ||
    fail "matrix-update asks the composite action for a render (spec: \"\" expected): the trial renders N and N+1 itself"
  block_has "$block" -F -e 'bash scripts/ci/update-trial.sh' ||
    fail "matrix-update does not run scripts/ci/update-trial.sh"
fi

# --- the CI replay parts -------------------------------------------------------------

# steps_of BLOCK: the steps of the lines of a job, from its steps: key on,
# comments and blank lines left out.
steps_of() {
  awk '
    /^    steps:/ { inside = 1; next }
    inside && /^    [A-Za-z_-]+:/ { exit }
    !inside || /^[[:space:]]*#/ || /^[[:space:]]*$/ { next }
    { print }
  ' <<<"$1"
}

# replayed_steps: the steps of the job of the CI of a render that a replay
# runs: every step but those that use an action and those that run on a pull
# request only (the replay is the first push of main).
replayed_steps() {
  steps_of "$(job_block "$render_ci" "$CI_JOB")" | awk '
    function flush() {
      text = "\n" step
      if (step != "" && text !~ /\n(      - |        )uses: / &&
        text !~ /\n        if: github\.event_name == .pull_request.\n/) printf "%s", step
      step = ""
    }
    /^      - / { flush() }
    { step = step $0 "\n" }
    END { flush() }
  '
}

# copied_steps BLOCK: the steps of a replay part after the commit of the render,
# without their working-directory lines.
copied_steps() {
  steps_of "$1" | awk -v commit="$COMMIT_STEP" -v directory="$RENDER_DIRECTORY" '
    $0 == commit { in_commit = 1; next }
    in_commit && /^      - / { in_commit = 0; after = 1 }
    !after || $0 == directory { next }
    { print }
  '
}

# env_lines TEXT INDENT: the lines of the env: key indented INDENT spaces, without
# comments, without blank lines and without their indentation.
env_lines() {
  awk -v head="$(printf '%*s' "$2" '')env:" -v indent="$2" '
    $0 == head { inside = 1; next }
    inside && /^[[:space:]]*(#|$)/ { next }
    inside {
      match($0, /^ */)
      if (RLENGTH <= indent) exit
      sub(/^ +/, "")
      print
    }
  ' <<<"$1"
}

# setup_uv FILE: the setup-uv action of FILE and the version it installs, trimmed.
setup_uv() {
  grep -A 2 -E -e 'uses: astral-sh/setup-uv@' "$1" |
    sed -n -E -e 's/^[[:space:]-]*(uses: astral-sh\/setup-uv@.*)$/\1/p' -e 's/^[[:space:]]*(version: .*)$/\1/p'
}

if [ ! -f "$render_ci" ]; then
  fail "blueprints/saas-b2b/.github/workflows/ci.yml is missing: no CI of a render to replay"
else
  ci_jobs="$(job_ids "$render_ci" | tr '\n' ' ')"
  [ "$ci_jobs" = "$CI_JOB " ] ||
    fail "the CI of a render has the jobs '$ci_jobs', the replay knows the job $CI_JOB alone"
  while IFS= read -r line; do
    used="${line#*uses: }"
    known=false
    for prefix in $CI_ACTIONS; do
      case "$used" in "$prefix"*) known=true ;; esac
    done
    [ "$known" = true ] ||
      fail "the job $CI_JOB of the CI of a render uses $used, which the replay does not run"
  done < <(steps_of "$(job_block "$render_ci" "$CI_JOB")" | grep -E -e '^(      - |        )uses: ' || true)
  [ "$(setup_uv "$render_ci")" = "$(setup_uv "$action")" ] ||
    fail "the CI of a render and the composite action do not install the same uv: $(setup_uv "$render_ci" | tr '\n' ' ')"
  expected_steps="$(replayed_steps)"
  [ -n "$expected_steps" ] || fail "the job $CI_JOB of the CI of a render has no step to replay"
  ci_text="$(cat "$render_ci")"
  expected_env="$(env_lines "$ci_text" 0; env_lines "$(job_block "$render_ci" "$CI_JOB")" 4)"
  renovate_comments="$(awk '/^env:/ { inside = 1; next } inside && /^[^ #]/ { exit } inside && /# renovate:/ { sub(/^ +/, ""); print }' "$render_ci")"
fi

# One replay part per combination of the table, the five of them (decision of
# the DSI of 2026-12-05, E29-6): the criterion of the MVP holds for every
# generated project.
name="matrix-ci"
check_part "$name$EACH"
block="$part_block"
if [ -n "$block" ]; then
  [ "$(matrix_combinations "$block")" = "$all_combinations" ] ||
    fail "$name runs '$(matrix_combinations "$block")', expected one replay per combination: $all_combinations"
  check_specs "$name" "$block"
  block_has "$block" -x -F -e '          tools: ""' ||
    fail "$name lets the composite action install tools (tools: \"\" expected): the replay has those of the CI of the render alone"
  block_has "$block" -x -F -e '          kind-kubectl: "false"' ||
    fail "$name lets the composite action put kind and kubectl on the PATH (kind-kubectl: \"false\" expected)"
  if ! block_has "$block" -x -F -e "$COMMIT_STEP"; then
    fail "$name does not commit the render before its hooks run ($COMMIT_STEP)"
  else
    commit="$(awk -v commit="$COMMIT_STEP" '$0 == commit { inside = 1; print; next } inside && /^      - / { exit } inside { print }' <<<"$block")"
    block_has "$commit" -x -F -e "$RENDER_DIRECTORY" ||
      fail "$name does not commit in the render ($RENDER_DIRECTORY)"
    if ! block_has "$commit" -F -e 'git add -A' || ! block_has "$commit" -F -e ' commit '; then
      fail "$name does not add and commit every file of the render"
    fi
  fi
fi
if [ -n "$block" ] && [ -n "${expected_steps:-}" ]; then
  copied="$(copied_steps "$block")"
  if [ "$copied" != "$expected_steps" ]; then
    fail "$name does not replay the steps of the job $CI_JOB of the CI of a render, as they are: $(diff <(printf '%s\n' "$expected_steps") <(printf '%s\n' "$copied") | tr '\n' ' ')"
  fi
  after_commit="$(steps_of "$block" | awk -v commit="$COMMIT_STEP" '
    $0 == commit { in_commit = 1; next }
    in_commit && /^      - / { in_commit = 0; after = 1 }
    after { print }
  ')"
  steps="$(grep -c -E -e '^      - ' <<<"$after_commit" || true)"
  directories="$(grep -c -x -F -e "$RENDER_DIRECTORY" <<<"$after_commit" || true)"
  [ "$steps" -eq "$directories" ] ||
    fail "$name has $steps step(s) after the commit and $directories with $RENDER_DIRECTORY: each runs in the render"
  env="$(env_lines "$block" 4)"
  [ "$env" = "${expected_env:-}" ] ||
    fail "$name does not have the env of the CI of a render: '$(tr '\n' ' ' <<<"$env")', expected '$(tr '\n' ' ' <<<"${expected_env:-}")'"
  while IFS= read -r comment; do
    [ -n "$comment" ] || continue
    block_has "$block" -x -F -e "      $comment" ||
      fail "$name lacks the comment '$comment' of the CI of a render: Renovate would not move its copy"
  done <<<"${renovate_comments:-}"
fi

# --- the plugin trial parts ----------------------------------------------------------

# One part per combination plays the path of the plugin with the CLI alone
# (spec 004, T019; FR-018, SC-002, SC-007): scripts/ci/plugin-trial.sh, from
# the interview to the first commit, task up included where the render has
# local/. The composite action installs the lock, the tools of the checks,
# Task, kind and kubectl, and renders nothing: the trial renders from its
# answers. The part installs pre-commit, which celian check and celian commit
# run, at the version of the CI of a render, under its Renovate comment; it
# gives Git an identity for the first commit; and it writes the durations to
# the summary of the job, whatever the trial gives.
readonly TRIAL_SCRIPT="scripts/ci/plugin-trial.sh"
readonly TRIAL_TOOLS="task conftest kubeconform kustomize tofu trivy betterleaks"
[ -f "$root/$TRIAL_SCRIPT" ] || fail "$TRIAL_SCRIPT is missing: no plugin trial to run"
render_pre_commit=""
[ ! -f "$render_ci" ] || render_pre_commit="$(sed -n -E 's/^  PRE_COMMIT_VERSION: (.*)$/\1/p' "$render_ci" | head -n 1)"
name="matrix-trial"
check_part "$name$EACH" "$NIGHT_GUARD"
block="$part_block"
if [ -n "$block" ]; then
  [ "$(matrix_combinations "$block")" = "$all_combinations" ] ||
    fail "$name runs '$(matrix_combinations "$block")', expected one trial per combination: $all_combinations"
  block_has "$block" -x -F -e '          spec: ""' ||
    fail "$name asks the composite action for a render (spec: \"\" expected): the trial renders from its answers"
  tools="$(sed -n -E 's/^          tools: (.*)$/\1/p' <<<"$block" | head -n 1)"
  for tool in $TRIAL_TOOLS; do
    case " $tools " in
      *" $tool "*) ;;
      *) fail "$name does not install $tool through the composite action (tools: $TRIAL_TOOLS)" ;;
    esac
  done
  if block_has "$block" -F -e 'kind-kubectl: "false"'; then
    fail "$name keeps kind and kubectl off the PATH: the static checks and task up need them"
  fi
  block_has "$block" -x -F -e "$COMBINATION_ENV" ||
    fail "$name does not give its combination to a step (COMBINATION)"
  block_has "$block" -F -e "bash $TRIAL_SCRIPT \"\$COMBINATION\" \"\$RUNNER_TEMP/trial\"" ||
    fail "$name does not run $TRIAL_SCRIPT on its combination into \$RUNNER_TEMP/trial"
  # shellcheck disable=SC2016 # the text of the workflow, matched as written
  block_has "$block" -x -F -e '          CELIAN_PYTHON: ${{ runner.temp }}/venv/bin/python' ||
    fail "$name does not give the trial the venv of the lock (CELIAN_PYTHON)"
  if [ -z "$render_pre_commit" ]; then
    fail "the CI of a render sets no PRE_COMMIT_VERSION: the trial cannot follow it"
  else
    block_has "$block" -x -F -e "      PRE_COMMIT_VERSION: $render_pre_commit" ||
      fail "$name does not install pre-commit $render_pre_commit, the version of the CI of a render"
  fi
  block_has "$block" -x -F -e '      # renovate: datasource=pypi depName=pre-commit' ||
    fail "$name lacks the Renovate comment of PRE_COMMIT_VERSION: Renovate would not move it"
  # shellcheck disable=SC2016 # the text of the workflow, matched as written
  block_has "$block" -F -e 'pre-commit==${PRE_COMMIT_VERSION}' ||
    fail "$name does not install pre-commit at PRE_COMMIT_VERSION"
  block_has "$block" -F -e 'git config --global user.email' ||
    fail "$name gives Git no identity: celian commit passes no GIT_* variable to Git (RS-07)"
  summary="$(awk '/^      - name: Write the durations to the summary of the job$/ { inside = 1; print; next } inside && /^      - / { exit } inside { print }' <<<"$block")"
  if [ -z "$summary" ]; then
    fail "$name does not write the durations to the summary of the job"
  else
    block_has "$summary" -x -F -e '        if: always()' ||
      fail "$name writes the durations only when the trial passes (if: always() expected)"
    # shellcheck disable=SC2016 # the text of the workflow, matched as written
    block_has "$summary" -F -e '"$RUNNER_TEMP/trial/durations.md" >> "$GITHUB_STEP_SUMMARY"' ||
      fail "$name does not copy durations.md of the trial to \$GITHUB_STEP_SUMMARY"
  fi
fi

grep -q -E -e '^  kind-kubectl:$' "$action" ||
  fail "the composite action has no input kind-kubectl: a replay part could not keep kind and kubectl off the PATH"
grep -q -x -F -e "      if: inputs.kind-kubectl == 'true'" "$action" ||
  fail "the composite action installs kind and kubectl whatever kind-kubectl says"

# --- the jobs that the verdict counts ------------------------------------------------

# scripts/ci/matrix-jobs.sh holds the jobs of the matrix in a list of its own
# (S45-1): one name per entry of the matrices of this workflow, as the name:
# of the job gives it with the combination of the entry, and the jobs named
# matrix-... without a matrix as they are. On a full run, every entry; on a
# light run, a pull request without ci:full, the entries of the parts without
# NIGHT_GUARD.
jobs_script="$root/scripts/ci/matrix-jobs.sh"
if [ ! -f "$jobs_script" ]; then
  fail "scripts/ci/matrix-jobs.sh is missing: no job of the matrix is counted one by one (S45-1)"
else
  from_workflow=""
  from_workflow_pr=""
  while IFS= read -r id; do
    block="$(job_block "$workflow" "$id")"
    name="$(sed -n -E 's/^    name: (.*)$/\1/p' <<<"$block" | head -n 1)"
    entries=""
    case "$name" in
      matrix-*"$EACH")
        for combination in $(matrix_combinations "$block"); do
          entries+="${name%"$EACH"} ($combination)"$'\n'
        done
        ;;
      matrix-*) entries="$name"$'\n' ;;
    esac
    from_workflow+="$entries"
    block_has "$block" -x -F -e "    $NIGHT_GUARD" || from_workflow_pr+="$entries"
  done < <(job_ids "$workflow")
  from_workflow="$(printf '%s' "$from_workflow" | sort)"
  from_workflow_pr="$(printf '%s' "$from_workflow_pr" | sort)"
  # CI_FULL true: a full run, every entry; false: a light run, the entries of
  # the parts without NIGHT_GUARD.
  for full in true false; do
    expected="$from_workflow"
    [ "$full" = true ] || expected="$from_workflow_pr"
    from_script="$(bash "$jobs_script" --expected "$full" 2>&1 | sort || true)"
    [ "$from_script" = "$expected" ] ||
      fail "matrix-jobs.sh --expected $full does not list the entries of the matrices that run when CI_FULL is $full: $(diff <(printf '%s\n' "$expected") <(printf '%s\n' "$from_script") | tr '\n' ' ')"
  done
  [ "$(wc -l <<<"$from_workflow_pr" | tr -d ' ')" -eq 12 ] ||
    fail "a light run has $(wc -l <<<"$from_workflow_pr" | tr -d ' ') entries of the matrix, expected the 12 of matrix-static and matrix-ci"
fi

# --- ci.yml ----------------------------------------------------------------------

if job_block "$ci" blueprint-matrix | grep -q .; then
  fail "ci.yml still has the job blueprint-matrix: the matrix lives in blueprint-matrix.yml"
fi
if grep -q -E -e 'matrix\.(name|spec|parity)' "$ci"; then
  fail "ci.yml still reads the entries of the former matrix"
fi

finish
