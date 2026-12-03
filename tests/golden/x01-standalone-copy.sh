#!/usr/bin/env bash
# control: X01
# carries: FR-013; constitution, principle IX
#
# The golden repo works as a project of its own. Copies it into a new Git
# repository, outside CELIAN, and checks there that its hooks pass on every
# file, that the validator of Renovate, kept to the manual stage, passes on
# renovate.json, that its commitlint refuses a message outside Conventional
# Commits and accepts one that follows them, that actionlint passes on its
# workflows, that its actions are pinned by SHA (S17 on the copy), and that
# Betterleaks passes on its history. GitHub runs no workflow from a subfolder
# (research RS-17): this copy is where they get exercised.
#
# The script belongs to CELIAN, not to the golden repo (D7 of 2026-12-02): it
# copies golden/saas-b2b out of CELIAN, so no render holds it.
#
# Needs git, pre-commit and betterleaks (golden/saas-b2b/tests/tools/install.sh <dir> betterleaks,
# then <dir> on the PATH), and the network: pre-commit installs the
# hook environments. The hook of the copy scans everything staged, so the whole
# tree, with the exception list of the copy. Runs in CI, in the job
# export of .github/workflows/golden-saas-b2b.yml.
set -euo pipefail

celian="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
root="$celian/golden/saas-b2b"

fail() {
  printf 'X01: %s\n' "$1" >&2
  exit 1
}

step() {
  printf '\n== X01: %s\n' "$1"
}

for tool in git pre-commit betterleaks; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    fail "$tool is not installed. X01 runs in CI, job export of golden-saas-b2b.yml."
  fi
done

workdir="$(mktemp -d)"
trap 'rm -rf "$workdir" 2>/dev/null || true' EXIT
copy="$workdir/project"
mkdir "$copy"

step "copy the golden repo into a new Git repository"
# The files Git tracks or would track: the copy holds what a commit holds,
# without ignored files such as .task/.
[ -d "$root" ] || fail "$root is missing."
git -C "$root" rev-parse --git-dir >/dev/null 2>&1 || fail "$root is not in a Git repository."
copied=0
while IFS= read -r -d '' file; do
  # A file deleted from the work tree but still in the index.
  [ -f "$root/$file" ] || continue
  mkdir -p "$copy/$(dirname "$file")"
  cp -p "$root/$file" "$copy/$file"
  copied=$((copied + 1))
done < <(git -C "$root" ls-files -z --cached --others --exclude-standard -- .)
[ "$copied" -gt 0 ] || fail "no file to copy from $root."
printf '%s files copied.\n' "$copied"

CDPATH='' cd -- "$copy"
git init -q
git config user.name "X01"
git config user.email "x01@saas-b2b.invalid"
git config commit.gpgsign false

[ -f .pre-commit-config.yaml ] || fail "the copy has no .pre-commit-config.yaml (FR-013)."

step "install the hooks of the copy"
pre-commit install
[ -x .git/hooks/pre-commit ] || fail "pre-commit install wrote no pre-commit hook."
[ -x .git/hooks/commit-msg ] || fail "pre-commit install wrote no commit-msg hook: default_install_hook_types must list commit-msg (FR-013)."

step "run every hook on every file"
git add -A
pre-commit run --all-files --show-diff-on-failure || fail "the hooks of the copy fail on its own files (FR-013)."

step "the validator of Renovate passes on renovate.json (manual stage)"
pre-commit run --hook-stage manual renovate-config-validator --all-files ||
  fail "the validator of Renovate refuses renovate.json (FR-013)."

step "commitlint refuses a message outside Conventional Commits, and accepts one that follows them"
bad_message="Update stuff"
good_message="feat: add the first note"
printf '%s\n' "$bad_message" >"$workdir/bad-message"
printf '%s\n' "$good_message" >"$workdir/good-message"
if pre-commit run commitlint --hook-stage commit-msg --commit-msg-filename "$workdir/bad-message"; then
  fail "commitlint accepted '$bad_message', which has no type (FR-013)."
fi
pre-commit run commitlint --hook-stage commit-msg --commit-msg-filename "$workdir/good-message" ||
  fail "commitlint refused '$good_message' (FR-013)."

step "the installed hooks refuse the commit of a bad message, then accept a good one"
if git commit -q -m "$bad_message"; then
  fail "git commit accepted '$bad_message': the commit-msg hook does not run commitlint (FR-013)."
fi
if git rev-parse -q --verify HEAD >/dev/null; then
  fail "a commit exists after a refused message."
fi
git commit -q -m "$good_message" || fail "git commit refused '$good_message'; see the hook output above."

step "actionlint passes on the workflows of the copy"
set -- .github/workflows/*.yml
[ -f "$1" ] || fail "the copy has no workflow in .github/workflows/ (FR-013)."
pre-commit run actionlint --files "$@" || fail "actionlint fails on the workflows of the copy."

step "every action of the copy is pinned by a full commit SHA (S17 on the copy)"
bash tests/static/s17-workflows.sh || fail "S17 fails on the workflows of the copy."

step "the secret scanner of the copy is Betterleaks, pinned, offline and scoped (S37 on the copy)"
bash tests/static/s37-secret-scanner.sh || fail "S37 fails on the copy (ADR-017)."

step "Betterleaks passes on the history of the copy, with its exception list"
betterleaks git . --config .betterleaks.toml --redact --verbose --no-banner ||
  fail "Betterleaks fails on the history of the copy (principle IX)."

printf '\nX01: the golden repo works as a project of its own.\n'
