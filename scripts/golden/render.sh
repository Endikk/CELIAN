#!/usr/bin/env bash
# Renders the spec of the golden repo with the celian CLI (spec 002, T092;
# FR-015). The golden repo is the render of the blueprint: only the blueprint
# is edited, then this script regenerates golden/saas-b2b/.
#
# Usage:
#   scripts/golden/render.sh              regenerate golden/saas-b2b/
#   scripts/golden/render.sh <directory>  render into <directory>, which must
#                                         not exist or be empty; the golden
#                                         repo is not touched (compare.sh)
#
# Run it through pre-commit, which provides Python and the pinned packages:
#   pre-commit run golden-render --hook-stage manual
# In the CI, CELIAN_PYTHON names the interpreter of the venv that holds the
# lock of apps/cli/requirements.lock. The CLI is run from the clone with
# `python -m celian` and PYTHONPATH=apps/cli/src, as the tests do: the installed
# package finds the blueprint relative to its own files, so it would not find
# this clone (E4-8, E12-1).
#
# `celian generate` renders a commit of the blueprint, HEAD by default, not the
# working tree. The script refuses a working tree whose copier.yml or
# blueprints/ differ from HEAD: the render would not be what the files say.
#
# The render holds three files that depend on the commit or on Git:
# .git/, .copier-answers.yml and celian.lock.yaml. The golden repo keeps none
# of them (FR-015).
set -euo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
readonly GOLDEN_DIR="golden/saas-b2b"
readonly GOLDEN_SPEC="schema/examples/valid/golden.yaml"
readonly NOT_KEPT=(.git .copier-answers.yml celian.lock.yaml)

die() {
  echo "render.sh: $1" >&2
  exit 1
}

[ "$#" -le 1 ] || die "usage: render.sh [<directory>]"
[ -f "$root/$GOLDEN_SPEC" ] || die "$GOLDEN_SPEC is missing."

# No Git setting of the machine or of a running hook reaches the render.
unset GIT_DIR GIT_INDEX_FILE GIT_WORK_TREE
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1

dirty="$(git -C "$root" status --porcelain --untracked-files=all -- copier.yml blueprints)"
[ -z "$dirty" ] || die "copier.yml or blueprints/ differ from HEAD, and the CLI renders HEAD. Commit first. Changed:
$dirty"

python="${CELIAN_PYTHON:-python}"
command -v "$python" >/dev/null 2>&1 || die "$python is not on PATH: run it with pre-commit, or set CELIAN_PYTHON."

celian() {
  PYTHONPATH="$root/apps/cli/src" "$python" -m celian "$@"
}

work="$(mktemp -d)"
trap 'rm -rf "$work" 2>/dev/null || true' EXIT

if [ "$#" -eq 1 ]; then
  destination="$1"
else
  destination="$work/render"
fi

celian generate "$root/$GOLDEN_SPEC" "$destination" || die "celian generate failed."

[ "$#" -eq 0 ] || exit 0

for name in "${NOT_KEPT[@]}"; do
  rm -rf "${destination:?}/$name"
done

# The render is complete: only now is the golden repo replaced.
rm -rf "${root:?}/${GOLDEN_DIR:?}"
mv "$destination" "$root/$GOLDEN_DIR"
echo "render.sh: $GOLDEN_DIR regenerated from $GOLDEN_SPEC."
