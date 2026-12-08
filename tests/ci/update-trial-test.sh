#!/usr/bin/env bash
# Tests of scripts/ci/update-trial.sh, the update trial of the blueprint matrix
# (spec 003, T020; FR-010, SC-004; research RS-06), with no network, no Python
# and no Copier. The script runs in a small Git repository laid out as CELIAN
# (two commits, so that HEAD^1 exists), and CELIAN_PYTHON names a stand-in for
# the CLI (tests/ci/fakes/update/python) that acts out
# contracts/cli-update.md on Taskfile.yml and README.md. The trial must:
# - pass when the update keeps to the contract: the real part from HEAD^1 to
#   HEAD exits 0, the synthetic part exits 3 with "conflict: Taskfile.yml",
#   keeps README.md and rewrites celian.lock.yaml, and the static checks pass
#   after the conflict is resolved on the side of N+1;
# - fail when one of those is missing, saying which;
# - leave the repository it runs in as it found it: N+1 lives in a clone;
# - refuse a template whose line 1 is no longer a plain line (C1 of R2), and
#   the line 1 of the real template is one.
#
# Usage: bash tests/ci/update-trial-test.sh
set -euo pipefail

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(CDPATH='' cd -- "$here/../.." && pwd)"
script="$root/scripts/ci/update-trial.sh"
fakes="$here/fakes/update"
readonly TEMPLATE="blueprints/saas-b2b/Taskfile.yml.jinja"

failures=0
fail() {
  failures=$((failures + 1))
  printf 'FAIL: %s\n' "$1"
}

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

# C1: the anchor of N+1 is line 1 of the real template, a line with no Jinja.
anchor="$(head -n 1 "$root/$TEMPLATE")"
case "$anchor" in
  "" | *"{"* | *"}"*) fail "line 1 of $TEMPLATE is empty or holds Jinja: the synthetic N+1 of the trial has no anchor ($anchor)" ;;
esac

if [ ! -f "$script" ]; then
  fail "scripts/ci/update-trial.sh is missing"
  printf '%s failure(s).\n' "$failures"
  exit 1
fi

# make_repo DIR [LINE1]: a repository laid out as CELIAN, with the script, a
# template whose line 1 is LINE1, and two commits.
make_repo() {
  local dir="$1" line="${2:-# Public tasks of the blueprint.}"
  mkdir -p "$dir/scripts/ci" "$dir/blueprints/saas-b2b" "$dir/schema/examples/valid" \
    "$dir/catalog" "$dir/apps/cli/src"
  cp "$script" "$dir/scripts/ci/update-trial.sh"
  printf '%s\nversion: 3\n' "$line" >"$dir/$TEMPLATE"
  printf '{}\n' >"$dir/schema/spec.schema.json"
  printf 'schema_version: 1\n' >"$dir/schema/examples/valid/golden.yaml"
  printf 'brick: x\n' >"$dir/catalog/x.yaml"
  printf '\n' >"$dir/apps/cli/src/.keep"
  git -C "$dir" init -q -b main
  git -C "$dir" add -A
  git -C "$dir" -c user.name=test -c user.email=test@example.invalid commit -q -m "chore: first"
  printf 'notes\n' >"$dir/NOTES.txt"
  git -C "$dir" add -A
  git -C "$dir" -c user.name=test -c user.email=test@example.invalid commit -q -m "chore: second"
}

out=""
status=0
log=""
# run_trial NAME REPO [VAR=VALUE...] -- ARG...: sets out, status and log.
run_trial() {
  local name="$1" repo="$2"
  shift 2
  local -a vars=()
  while [ "$#" -gt 0 ] && [ "$1" != -- ]; do
    vars+=("$1")
    shift
  done
  shift
  log="$work/$name.log"
  : >"$log"
  status=0
  out="$(env CELIAN_PYTHON="$fakes/python" FAKE_LOG="$log" ${vars[@]+"${vars[@]}"} \
    bash "$repo/scripts/ci/update-trial.sh" "$@" 2>&1)" || status=$?
}

expect_status() {
  if [ "$2" = ok ] && [ "$status" -ne 0 ]; then
    fail "$1: exit $status, expected 0. Output: $out"
  elif [ "$2" = failed ] && [ "$status" -eq 0 ]; then
    fail "$1: exit 0, expected a failure. Output: $out"
  fi
}

expect_out() {
  grep -q -F -e "$2" <<<"$out" || fail "$1: the output does not say \"$2\". Output: $out"
}

# --- usage -------------------------------------------------------------------------

make_repo "$work/usage"
run_trial no-argument "$work/usage" --
expect_status "no argument" failed
run_trial bad-spec "$work/usage" -- "../golden.yaml"
expect_status "a spec name with a path" failed
run_trial missing-spec "$work/usage" -- "absent.yaml"
expect_status "a spec that does not exist" failed

# --- a trial that keeps to the contract ----------------------------------------------

make_repo "$work/pass"
head_before="$(git -C "$work/pass" rev-parse HEAD)"
parent="$(git -C "$work/pass" rev-parse HEAD^1)"
run_trial pass "$work/pass" -- golden.yaml
expect_status "the update keeps to the contract" ok
grep -q -F -e "generate --blueprint-ref $parent" "$log" ||
  fail "the real part does not generate the project at HEAD^1 ($parent). Calls: $(cat "$log")"
grep -q -E -e "update .* --blueprint-ref $head_before( |$)" "$log" ||
  fail "the real part does not update the project to HEAD ($head_before). Calls: $(cat "$log")"
grep -q -F -e "generate --blueprint-ref $head_before" "$log" ||
  fail "the synthetic part does not generate the project at N, HEAD ($head_before). Calls: $(cat "$log")"
n1="$(sed -n -E 's/.*update .* --blueprint-ref ([0-9a-f]{40}).*/\1/p' "$log" | grep -v -x -e "$head_before" | head -n 1)"
if [ -z "$n1" ]; then
  fail "the synthetic part does not update the project to a commit N+1 of its own. Calls: $(cat "$log")"
elif git -C "$work/pass" cat-file -e "$n1^{commit}" 2>/dev/null; then
  fail "N+1 ($n1) was written into the repository the trial runs in: it belongs to a clone"
fi
[ "$(git -C "$work/pass" rev-parse HEAD)" = "$head_before" ] ||
  fail "the trial moved HEAD of the repository it runs in"
[ -z "$(git -C "$work/pass" status --porcelain --untracked-files=all)" ] ||
  fail "the trial left changes in the repository it runs in: $(git -C "$work/pass" status --porcelain)"
expect_out "the update keeps to the contract" "fake run-static"

# --- a trial that must fail ----------------------------------------------------------

make_repo "$work/fail"
run_trial no-conflict "$work/fail" FAKE_UPDATE_MODE=no-conflict -- golden.yaml
expect_status "no conflict on the same line changed twice" failed
expect_out "no conflict on the same line changed twice" "3"

run_trial lose-readme "$work/fail" FAKE_UPDATE_MODE=lose-readme -- golden.yaml
expect_status "README.md loses the change of the project" failed
expect_out "README.md loses the change of the project" "README.md"

run_trial no-lock "$work/fail" FAKE_UPDATE_MODE=no-lock -- golden.yaml
expect_status "celian.lock.yaml not rewritten" failed
expect_out "celian.lock.yaml not rewritten" "celian.lock.yaml"

run_trial refuse "$work/fail" FAKE_UPDATE_MODE=refuse -- golden.yaml
expect_status "the update refuses" failed

run_trial static-fails "$work/fail" FAKE_STATIC_STATUS=1 -- golden.yaml
expect_status "the static checks fail after the update" failed
expect_out "the static checks fail after the update" "tests/run-static.sh"

# A template whose line 1 holds Jinja: the anchor is gone, the trial says so
# before it updates anything.
# shellcheck disable=SC2016 # a Jinja tag, written as is
make_repo "$work/jinja" '# Public tasks of {{ project_name }}.'
run_trial jinja "$work/jinja" -- golden.yaml
expect_status "line 1 of the template holds Jinja" failed
expect_out "line 1 of the template holds Jinja" "line 1"

if [ "$failures" -gt 0 ]; then
  printf '%s failure(s).\n' "$failures"
  exit 1
fi
printf 'update-trial-test: all cases pass.\n'
