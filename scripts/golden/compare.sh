#!/usr/bin/env bash
# Renders the spec of the golden repo into a new folder and compares the render
# with golden/saas-b2b/ (spec 002, T092; FR-015; SC-004). Exits 1 and names
# every file that differs, that the render lacks, or that the render adds. A
# file whose executable bit differs is named too.
#
# Not compared: .git/, .copier-answers.yml and celian.lock.yaml at the root of
# the render. They depend on the commit of the blueprint.
#
# Usage: scripts/golden/compare.sh
# Environment: CELIAN_PYTHON, as for render.sh. The render is made by
# render.sh, so the same rules apply (the CLI renders HEAD).
set -euo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
golden="$root/golden/saas-b2b"

die() {
  echo "compare.sh: $1" >&2
  exit 1
}

[ -d "$golden" ] || die "$golden is missing."

work="$(mktemp -d)"
trap 'rm -rf "$work" 2>/dev/null || true' EXIT
built="$work/render"

bash "$root/scripts/golden/render.sh" "$built"

# list_files DIRECTORY OUTPUT: the sorted paths of the files, relative, without
# the three entries of the root that the golden repo does not keep.
list_files() {
  (
    CDPATH='' cd -- "$1"
    find . -type f \
      -not -path './.git/*' \
      -not -path ./.copier-answers.yml \
      -not -path ./celian.lock.yaml |
      sed 's|^\./||' | LC_ALL=C sort
  ) >"$2"
}

# is_executable FILE: prints yes or no.
is_executable() {
  if [ -x "$1" ]; then echo yes; else echo no; fi
}

list_files "$built" "$work/built.txt"
list_files "$golden" "$work/golden.txt"

problems="$work/problems.txt"
: >"$problems"

while IFS= read -r name; do
  echo "missing from the render: $name" >>"$problems"
done < <(LC_ALL=C comm -13 "$work/built.txt" "$work/golden.txt")

while IFS= read -r name; do
  echo "only in the render: $name" >>"$problems"
done < <(LC_ALL=C comm -23 "$work/built.txt" "$work/golden.txt")

while IFS= read -r name; do
  if ! cmp -s "$built/$name" "$golden/$name"; then
    echo "differs: $name" >>"$problems"
  elif [ "$(is_executable "$built/$name")" != "$(is_executable "$golden/$name")" ]; then
    echo "mode differs: $name" >>"$problems"
  fi
done < <(LC_ALL=C comm -12 "$work/built.txt" "$work/golden.txt")

if [ -s "$problems" ]; then
  count="$(wc -l <"$problems" | tr -d ' ')"
  echo "compare.sh: $count file(s) differ between the render of golden.yaml and golden/saas-b2b:" >&2
  cat "$problems" >&2
  echo "Edit the blueprint, commit, then run: pre-commit run golden-render --hook-stage manual" >&2
  exit 1
fi

echo "compare.sh: the render of golden.yaml equals golden/saas-b2b."
