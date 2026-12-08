#!/usr/bin/env bash
# The update trial of the blueprint matrix (spec 003, T020; FR-010, SC-004;
# research RS-06), run by the job matrix-update of
# .github/workflows/blueprint-matrix.yml on a checkout with its whole history
# (fetch-depth: 0). It drives `celian update` along its contract
# (specs/003-validation-pipeline/contracts/cli-update.md) in two parts:
# - real: a project generated at HEAD^1, committed, then updated to HEAD. It
#   must exit 0 and write HEAD into celian.lock.yaml. On a push of main, HEAD^1
#   is the commit before the squash merge; on a pull request, the checkout is
#   the merge commit and HEAD^1 its first parent, the base (the job prints what
#   it found, research RS-06);
# - synthetic: N is HEAD; N+1 is a commit made in a clone, which rewrites line
#   1 of blueprints/saas-b2b/Taskfile.yml.jinja, a plain line. A project
#   generated at N and committed changes the same line of its Taskfile.yml, and
#   line 1 of README.md, a file of _skip_if_exists. The update to N+1 must exit
#   3 with "conflict: Taskfile.yml" and no other conflict, keep README.md and
#   write N+1 into celian.lock.yaml. The conflict is then resolved on the side
#   of N+1 ("after updating", the second side of git merge-file), and
#   tests/run-static.sh of the project must pass.
#
# Everything happens in a clone of the repository, in a temporary folder: the
# checkout keeps its HEAD and its files. The CLI runs from that clone, so N+1
# is a commit of the repository that carries it (ADR-002, condition 3). No Git
# setting of the machine reaches it, as in scripts/golden/render.sh.
#
# Usage: scripts/ci/update-trial.sh <example spec of schema/examples/valid/>
# Environment: CELIAN_PYTHON, the interpreter that holds the lock of
# apps/cli/requirements.lock (python by default), as for scripts/golden/render.sh.
# Exits 0 when both parts pass, 1 when one fails (each failure named), 2 on a
# wrong call or a checkout that cannot hold the trial.
set -euo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
readonly TEMPLATE="blueprints/saas-b2b/Taskfile.yml.jinja"
readonly LOCK="celian.lock.yaml"
# The three lines of the synthetic part, plain text that no static check reads.
readonly BLUEPRINT_LINE="# Public tasks, line 1 as the blueprint N+1 of the update trial writes it."
readonly PROJECT_TASKFILE_LINE="# Public tasks, line 1 as the project of the update trial changed it."
readonly PROJECT_README_LINE="# Project of the update trial"
readonly CONFLICT_EXIT=3

failures=0
say() {
  printf 'update-trial: %s\n' "$1"
}
fail() {
  failures=$((failures + 1))
  printf 'update-trial: FAIL: %s\n' "$1" >&2
}
die() {
  printf 'update-trial: %s\n' "$1" >&2
  exit 2
}

[ "$#" -eq 1 ] || die "usage: scripts/ci/update-trial.sh <example spec of schema/examples/valid/>"
spec_name="$1"
[[ $spec_name =~ ^[a-z0-9-]+\.yaml$ ]] || die "'$spec_name' is not the name of an example spec, such as golden.yaml."

python="${CELIAN_PYTHON:-python}"
command -v "$python" >/dev/null 2>&1 || die "$python is not on PATH: set CELIAN_PYTHON."

unset GIT_DIR GIT_INDEX_FILE GIT_WORK_TREE
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
# The identity of the commits of the trial, and of those that Copier makes in
# its scratch repositories.
export GIT_AUTHOR_NAME=update-trial GIT_AUTHOR_EMAIL=update-trial@example.invalid
export GIT_COMMITTER_NAME=update-trial GIT_COMMITTER_EMAIL=update-trial@example.invalid

[ "$(git -C "$root" rev-parse --is-shallow-repository)" = false ] ||
  die "the checkout is shallow: N, HEAD^1 and the version of the blueprint need the whole history (fetch-depth: 0)."
n="$(git -C "$root" rev-parse HEAD)"
n_before="$(git -C "$root" rev-parse --verify --quiet 'HEAD^1^{commit}')" ||
  die "HEAD ($n) has no parent: the real part needs HEAD^1."
parents=$(($(git -C "$root" rev-list --parents -n 1 HEAD | wc -w) - 1))
say "HEAD is $n, with $parents parent(s); HEAD^1 is $n_before."
# What HEAD^1 is on a pull request, for the gap of the step (research RS-06).
if [ -n "${GITHUB_BASE_REF:-}" ]; then
  if base="$(git -C "$root" rev-parse --verify --quiet "refs/remotes/origin/$GITHUB_BASE_REF^{commit}")"; then
    if [ "$base" = "$n_before" ]; then
      say "HEAD^1 is the tip of the base branch $GITHUB_BASE_REF."
    else
      say "HEAD^1 is not the tip of the base branch $GITHUB_BASE_REF ($base)."
    fi
  else
    say "the base branch $GITHUB_BASE_REF is not in the checkout."
  fi
fi

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
clone="$work/celian"
# A local clone copies every object, the commit that HEAD names included.
git clone --quiet --no-checkout "$root" "$clone"
git -C "$clone" checkout --quiet --detach "$n"
[ -f "$clone/schema/examples/valid/$spec_name" ] || die "schema/examples/valid/$spec_name does not exist at $n."

# celian ARG...: the CLI of the clone, run from the temporary folder.
celian() {
  (CDPATH='' cd -- "$work" && PYTHONPATH="$clone/apps/cli/src" "$python" -m celian "$@")
}

# generate_project REF DESTINATION: the project of the example spec at REF,
# committed, so that the update finds a clean repository with a commit.
generate_project() {
  celian generate --blueprint-ref "$1" \
    --schema "$clone/schema/spec.schema.json" --catalog "$clone/catalog" \
    "$clone/schema/examples/valid/$spec_name" "$2"
  git -C "$2" add -A
  git -C "$2" commit --quiet -m "chore: generate the project at $1"
}

# update_project PROJECT REF NAME: celian update, its output kept in
# $work/NAME.out and $work/NAME.err and shown. Sets update_code.
update_code=0
update_project() {
  update_code=0
  celian update "$1" --blueprint-ref "$2" \
    --schema "$clone/schema/spec.schema.json" --catalog "$clone/catalog" \
    >"$work/$3.out" 2>"$work/$3.err" || update_code=$?
  cat "$work/$3.out" "$work/$3.err"
}

# lock_sha PROJECT: the blueprint_sha of celian.lock.yaml, quoted or not.
lock_sha() {
  local quote="[\"']?"
  sed -n -E "s/^blueprint_sha:[[:space:]]*$quote([0-9a-f]{40})${quote}[[:space:]]*\$/\\1/p" "$1/$LOCK"
}

# replace_line1 FILE TEXT: line 1 of FILE becomes TEXT; the other lines and the
# mode of FILE stay as they are.
replace_line1() {
  {
    printf '%s\n' "$2"
    tail -n +2 "$1"
  } >"$work/line1"
  cat "$work/line1" >"$1"
}

# keep_after FILE: each conflict block keeps the side of N+1, the second side
# of git merge-file (https://git-scm.com/docs/git-merge-file, read on
# 2026-12-03); a diff3 base section goes too. A line of equals signs outside
# a block stays.
keep_after() {
  awk '
    /^<<<<<<< / { side = "current"; next }
    side == "current" && /^\|\|\|\|\|\|\|( |$)/ { side = "base"; next }
    side != "" && /^=======$/ { side = "other"; next }
    side == "other" && /^>>>>>>> / { side = ""; next }
    side == "current" || side == "base" { next }
    { print }
  ' "$1" >"$work/resolved"
  cat "$work/resolved" >"$1"
}

# --- real: HEAD^1 to HEAD ---------------------------------------------------------

say "real part: the project at HEAD^1, updated to HEAD."
real="$work/real"
generate_project "$n_before" "$real"
update_project "$real" "$n" real
if [ "$update_code" -ne 0 ]; then
  fail "real part: celian update from HEAD^1 to HEAD exited $update_code, 0 expected."
elif [ "$(lock_sha "$real")" != "$n" ]; then
  fail "real part: $LOCK does not name HEAD ($n) after the update."
else
  say "real part: passed."
fi

# --- synthetic: N to a commit N+1 that conflicts -----------------------------------

say "synthetic part: N is HEAD, N+1 rewrites line 1 of $TEMPLATE."
anchor="$(head -n 1 "$clone/$TEMPLATE")"
case "$anchor" in
  "" | *"{"* | *"}"*)
    fail "synthetic part: line 1 of $TEMPLATE is empty or holds Jinja: N+1 has no plain line to rewrite (C1 of research R2)."
    exit 1
    ;;
esac

synthetic="$work/synthetic"
generate_project "$n" "$synthetic"
[ "$(head -n 1 "$synthetic/Taskfile.yml")" = "$anchor" ] ||
  fail "synthetic part: line 1 of Taskfile.yml of the project is not line 1 of $TEMPLATE."
replace_line1 "$synthetic/Taskfile.yml" "$PROJECT_TASKFILE_LINE"
replace_line1 "$synthetic/README.md" "$PROJECT_README_LINE"
git -C "$synthetic" commit --quiet -am "docs: change line 1 of Taskfile.yml and README.md"

replace_line1 "$clone/$TEMPLATE" "$BLUEPRINT_LINE"
git -C "$clone" commit --quiet -am "chore: rewrite line 1 of the Taskfile template (update trial)"
n1="$(git -C "$clone" rev-parse HEAD)"
say "synthetic part: N+1 is $n1, in the clone only."

update_project "$synthetic" "$n1" synthetic
if [ "$update_code" -ne "$CONFLICT_EXIT" ]; then
  fail "synthetic part: celian update exited $update_code, $CONFLICT_EXIT expected: the project and N+1 changed the same line of Taskfile.yml."
fi
conflicts="$(sed -n -E 's/^conflict: ([^:]+)(:.*)?$/\1/p' "$work/synthetic.err" | LC_ALL=C sort -u)"
[ "$conflicts" = Taskfile.yml ] ||
  fail "synthetic part: the conflicts reported are [$(tr '\n' ' ' <<<"$conflicts")], Taskfile.yml alone expected."
[ "$(head -n 1 "$synthetic/README.md")" = "$PROJECT_README_LINE" ] ||
  fail "synthetic part: README.md lost the change of the project: it is in _skip_if_exists of copier.yml."
[ "$(lock_sha "$synthetic")" = "$n1" ] ||
  fail "synthetic part: $LOCK does not name N+1 ($n1) after the update."
rejects="$(find "$synthetic" -name '*.rej' -not -path '*/.git/*')"
[ -z "$rejects" ] || fail "synthetic part: rejected hunks left: $rejects"

if [ "$update_code" -eq "$CONFLICT_EXIT" ]; then
  keep_after "$synthetic/Taskfile.yml"
  if grep -q -E -e '^(<<<<<<<|>>>>>>>) ' "$synthetic/Taskfile.yml"; then
    fail "synthetic part: conflict markers left in Taskfile.yml after the resolution."
  fi
  [ "$(head -n 1 "$synthetic/Taskfile.yml")" = "$BLUEPRINT_LINE" ] ||
    fail "synthetic part: after the resolution, line 1 of Taskfile.yml is not the one of N+1."
  git -C "$synthetic" add Taskfile.yml
  unmerged="$(git -C "$synthetic" diff --name-only --diff-filter=U)"
  [ -z "$unmerged" ] || fail "synthetic part: paths still unmerged: $unmerged"
  say "synthetic part: conflict resolved on the side of N+1; tests/run-static.sh of the project."
  if ! (CDPATH='' cd -- "$synthetic" && bash tests/run-static.sh); then
    fail "synthetic part: tests/run-static.sh fails on the project updated to N+1."
  fi
fi

if [ "$failures" -gt 0 ]; then
  say "$failures failure(s)."
  exit 1
fi
say "both parts passed."
