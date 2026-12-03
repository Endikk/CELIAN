#!/usr/bin/env bash
# Tests of the shape of the workflow of the blueprint matrix (spec 003, T004;
# FR-001, FR-006; D24, research RS-04), with no network and no container
# engine. It reads .github/workflows/blueprint-matrix.yml, the composite action
# .github/actions/render-combination/action.yml and .github/workflows/ci.yml:
# - the workflow runs on every pull request and on every push of main, with no
#   paths filter (a required check whose workflow does not start stays pending)
#   and without the edited event of ci.yml;
# - a job changes tells code from documentation with scripts/ci/changed-code.sh;
# - one explicit job per part, no strategy.matrix, so that the verdict reads the
#   result of each part: matrix-static (<combination>) for the five combinations
#   of tests/matrix/test_matrix_combinations.py, each on its own example spec;
# - every part waits for changes and skips on documentation alone, renders
#   through the composite action, reads the repository only and keeps no
#   credential in the checkout;
# - every third-party action is pinned by a full SHA with its tag in a comment;
# - ci.yml no longer runs the matrix.
#
# Usage: bash tests/ci/matrix-workflow-test.sh
set -euo pipefail

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(CDPATH='' cd -- "$here/../.." && pwd)"
workflow="$root/.github/workflows/blueprint-matrix.yml"
action="$root/.github/actions/render-combination/action.yml"
ci="$root/.github/workflows/ci.yml"
combinations="$root/tests/matrix/test_matrix_combinations.py"
readonly ACTION_USE="uses: ./.github/actions/render-combination"
readonly GUARD="if: needs.changes.outputs.code == 'true'"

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
block_has "$triggers" -x -e '  push:' ||
  fail "the workflow does not run on push"
block_has "$triggers" -x -e '    branches: \[main\]' ||
  fail "the push trigger is not limited to main (branches: [main])"
if grep -q -E '^[[:space:]]+(paths|paths-ignore):' "$workflow"; then
  fail "the workflow has a paths filter: a required check whose workflow does not start stays pending (RS-04)"
fi
if block_has "$triggers" -F -e 'edited'; then
  fail "the workflow runs on edited: a new title of the pull request would start the matrix again"
fi
grep -q -x -e 'permissions:' "$workflow" ||
  fail "the workflow has no top-level permissions"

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
  if block_has "$block" -E -e '^    strategy:'; then
    fail "the job $id has a strategy: a matrix job gives the verdict one result for all its entries (RS-04)"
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
for needed in 'cli/requirements.lock' 'golden/saas-b2b/tests/tools/install.sh' \
  'scripts/ci/install-kind-kubectl.sh' '-m celian generate'; do
  grep -q -F -e "$needed" "$action" || fail "the composite action does not use $needed"
done

# --- the static parts ------------------------------------------------------------

table="$(sed -n -E 's/^    "([a-z-]+)": \("([a-z.-]+\.yaml)", .*/\1 \2/p' "$combinations")"
[ "$(wc -l <<<"$table" | tr -d ' ')" -eq 5 ] ||
  fail "tests/matrix/test_matrix_combinations.py does not list five combinations: $table"

# check_part NAME: the job named NAME exists once, waits for changes, skips on
# documentation alone and renders through the composite action. Sets
# part_block to its lines, empty when there is no such job. Not called in a
# subshell: fail counts in this shell.
part_block=""
check_part() {
  local name="$1" id count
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
  block_has "$part_block" -x -F -e "    $GUARD" ||
    fail "$name does not skip on documentation alone ($GUARD)"
  block_has "$part_block" -F -e "$ACTION_USE" ||
    fail "$name does not render through .github/actions/render-combination"
}

while read -r combination spec; do
  [ -n "$combination" ] || continue
  check_part "matrix-static ($combination)"
  block="$part_block"
  [ -n "$block" ] || continue
  block_has "$block" -x -F -e "          spec: $spec" ||
    fail "matrix-static ($combination) does not render $spec"
  block_has "$block" -F -e 'bash tests/run-static.sh' ||
    fail "matrix-static ($combination) does not run tests/run-static.sh on the render"
  block_has "$block" -F -e "-k \"$combination and not path_tests\"" ||
    fail "matrix-static ($combination) does not run the matrix tests of its combination"
done <<<"$table"

# --- the boot parts --------------------------------------------------------------

# A short start on kind for local-lite, local-standard and both-lite (FR-002,
# research RS-01), and for no other combination: one cluster per job, since the
# ports of the gateway are fixed.
readonly BOOT_COMBINATIONS="local-lite local-standard both-lite"
for combination in $BOOT_COMBINATIONS; do
  spec="$(awk -v name="$combination" '$1 == name { print $2 }' <<<"$table")"
  check_part "matrix-boot ($combination)"
  block="$part_block"
  [ -n "$block" ] || continue
  block_has "$block" -x -F -e "          spec: $spec" ||
    fail "matrix-boot ($combination) does not render $spec"
  block_has "$block" -x -F -e "          tools: task" ||
    fail "matrix-boot ($combination) does not install Task through the composite action (tools: task)"
  block_has "$block" -F -e "bash scripts/ci/boot-render.sh \"\$RUNNER_TEMP/render\" $combination" ||
    fail "matrix-boot ($combination) does not start its render with scripts/ci/boot-render.sh"
  if block_has "$block" -F -e 'PROFILE'; then
    fail "matrix-boot ($combination) sets PROFILE: the render chooses its own profile (D23)"
  fi
done
boots="$(grep -c -E -e '^    name: matrix-boot \(' "$workflow" || true)"
[ "$boots" -eq 3 ] ||
  fail "$boots boot parts, expected three: $BOOT_COMBINATIONS (FR-002)"

# --- the update trial --------------------------------------------------------------

# One part replays an update from N to N+1 (FR-010, research RS-06). It needs
# the whole history: N and HEAD^1 must be in the clone that Copier reproduces,
# and a shallow clone skews the version that refuses a downgrade.
check_part "matrix-update"
block="$part_block"
if [ -n "$block" ]; then
  block_has "$block" -x -F -e '          fetch-depth: 0' ||
    fail "matrix-update does not fetch the whole history (fetch-depth: 0, research RS-06)"
  block_has "$block" -x -F -e '          spec: ""' ||
    fail "matrix-update asks the composite action for a render (spec: \"\" expected): the trial renders N and N+1 itself"
  block_has "$block" -F -e 'bash scripts/ci/update-trial.sh' ||
    fail "matrix-update does not run scripts/ci/update-trial.sh"
fi

# --- ci.yml ----------------------------------------------------------------------

if job_block "$ci" blueprint-matrix | grep -q .; then
  fail "ci.yml still has the job blueprint-matrix: the matrix lives in blueprint-matrix.yml"
fi
if grep -q -E -e 'matrix\.(name|spec|parity)' "$ci"; then
  fail "ci.yml still reads the entries of the former matrix"
fi

finish
