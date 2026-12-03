#!/usr/bin/env bash
# Applies the GitHub settings of saas-b2b that are kept in the repository as code.
# Usage: scripts/github/apply-settings.sh [owner/repo]
# You run it, once, after the repository exists on GitHub and holds its first
# commit, from a terminal where `gh` is signed in with an account that has the
# administration rights of the repository. Run it again after a copier update:
# it replaces the ruleset by the one of this folder. No workflow runs it: a
# workflow that sets the settings of its own repository would need an
# administration secret stored in the repository, which this project never has.
# The script holds no credential. `gh` uses your own session.
#
# What it sets:
# - squash merge only, the title of the pull request as the commit;
# - the default token of the workflows stays read-only, and release-please may
#   open its pull request;
# - a pull request from an external contributor waits for an approval before
#   its workflows run;
# - the ruleset of .github/rulesets/main.json on the default branch, which asks
#   for the review of the code owners (.github/CODEOWNERS).
# Exit codes: 0 when everything is in place; 1 for a missing tool or file; 3 when
# GitHub refused to list the rulesets: the other settings are applied, the
# ruleset is not, and a script that chains this one must stop there.
# The required checks of the ruleset carry the integration_id of the GitHub
# Actions app (15368, read on api.github.com/apps/github-actions on 2026-12-03):
# another app cannot post a status with the same name.
# Needs: gh, jq.
set -euo pipefail

for tool in gh jq; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "apply-settings.sh: $tool is not on PATH." >&2
    exit 1
  fi
done

repo="${1:-$(gh repo view --json nameWithOwner --jq .nameWithOwner)}"
root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
ruleset_file="$root/.github/rulesets/main.json"

if [[ ! -f "$ruleset_file" ]]; then
  echo "apply-settings.sh: $ruleset_file is missing." >&2
  exit 1
fi

echo "Repository: $repo"

# Squash merge only: the title of the pull request becomes the commit on main,
# and commitlint checks that title in CI.
gh api --method PATCH "repos/$repo" \
  -F allow_squash_merge=true \
  -F allow_merge_commit=false \
  -F allow_rebase_merge=false \
  -F delete_branch_on_merge=true \
  -f squash_merge_commit_title=PR_TITLE \
  -f squash_merge_commit_message=COMMIT_MESSAGES >/dev/null
echo "Merge settings applied."

# release-please opens its release pull request with the workflow token, which
# needs this permission. The default token stays read-only. It also lets a
# workflow of this repository approve a pull request: keep persons, never the
# account of a workflow, in .github/CODEOWNERS.
gh api --method PUT "repos/$repo/actions/permissions/workflow" \
  -f default_workflow_permissions=read \
  -F can_approve_pull_request_reviews=true >/dev/null
echo "Workflow permissions applied."

# The CI can hold a runner for a long time, so a pull request from a fork must
# not start a run unprompted. all_external_contributors is the strictest of the
# three values: anyone who is not a member or owner needs an approval from a
# maintainer, merged history or not.
# Source: PUT /repos/{owner}/{repo}/actions/permissions/fork-pr-contributor-approval,
# body approval_policy, 204 on success
# https://docs.github.com/en/rest/actions/permissions (read on 2026-11-26).
gh api --method PUT "repos/$repo/actions/permissions/fork-pr-contributor-approval" \
  -f approval_policy=all_external_contributors >/dev/null
echo "Fork pull request approval applied."

# Rulesets are enforced on public repositories, and on private ones only under
# some plans: which plans is not established. When GitHub refuses the read, the
# script says what is not in place, and which setting to make by hand, rather
# than let a missing review of the code owners go unnoticed.
if ! rulesets="$(gh api "repos/$repo/rulesets" 2>&1)"; then
  {
    echo "Ruleset NOT applied: GitHub refused to list the rulesets of $repo."
    echo "GitHub answered: $rulesets"
    echo "Without it, nothing asks for the review of the code owners. Make the same rules by hand,"
    echo "on the default branch, from $ruleset_file: require a pull request,"
    echo "require_code_owner_review, squash merge only, and the required status checks it lists."
  } >&2
  exit 3
fi

ruleset_id="$(jq -r '.[] | select(.name == "main") | .id' <<<"$rulesets")"
if [[ -n "$ruleset_id" ]]; then
  gh api --method PUT "repos/$repo/rulesets/$ruleset_id" --input "$ruleset_file" >/dev/null
  echo "Ruleset main updated."
else
  gh api --method POST "repos/$repo/rulesets" --input "$ruleset_file" >/dev/null
  echo "Ruleset main created."
fi
