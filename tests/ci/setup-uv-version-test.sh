#!/usr/bin/env bash
# Tests that every call of astral-sh/setup-uv fixes the version of uv (spec
# 003, T041; E22-17; principle VI), with no network. The action is pinned by
# SHA, but without its version input it installs the latest uv (README of the
# action at the pinned SHA), and that uv installs the lock with
# --require-hashes: a uv published the same day would escape the 7 days.
# It reads each file of .github/workflows/, .github/actions/ and
# blueprints/saas-b2b/.github/ that names the action:
# - each step that uses astral-sh/setup-uv has a with: block and, in it, a
#   version: input;
# - the version is exact, X.Y.Z: a range or latest lets a new uv in, and an
#   expression is skipped by the github-actions manager of Renovate, which
#   reads this input (lib/modules/manager/github-actions/known-actions/
#   github-releases.ts, tag 45.12.0, read on 2026-12-04);
# - every call holds the same version, in CELIAN and in the blueprint;
# - CELIAN and the blueprint each hold one call at least.
# The golden repo is the render of the blueprint, kept equal to it by the job
# golden-render: it is not read here. The parser is first run on samples,
# failing and passing, so that a change of it cannot pass the files unread.
#
# Usage: bash tests/ci/setup-uv-version-test.sh
set -euo pipefail

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(CDPATH='' cd -- "$here/../.." && pwd)"
readonly ACTION="astral-sh/setup-uv@"
readonly BLUEPRINT_DIR="blueprints/saas-b2b/.github"

failures=0
fail() {
  failures=$((failures + 1))
  printf 'FAIL: %s\n' "$1"
}

# steps FILE: one line per step of FILE that uses setup-uv, tab-separated:
# "ok", the line of the uses: key and the version, or "bad", the line and the
# reason. A step starts at its "- " and holds the lines indented deeper than
# that dash, so a version: of the next step is never read.
steps() {
  awk '
    function indent(text) { match(text, /^ */); return RLENGTH }
    function skipped(text) { return text ~ /^[[:space:]]*(#.*)?$/ }
    function value_of(text,   value) {
      value = text
      sub(/^[[:space:]]*version:[[:space:]]*/, "", value)
      sub(/[[:space:]]+#.*$/, "", value)
      sub(/[[:space:]]+$/, "", value)
      if (value ~ /^".*"$/ || value ~ /^\047.*\047$/)
        value = substr(value, 2, length(value) - 2)
      return value
    }
    { line[NR] = $0 }
    END {
      for (i = 1; i <= NR; i++) {
        if (line[i] !~ /^[[:space:]]*(- )?uses:[[:space:]]*["\047]?astral-sh\/setup-uv@/)
          continue
        dash = (line[i] ~ /^ *- /)
        key = indent(line[i]) + (dash ? 2 : 0)
        first = i
        if (!dash) {
          for (j = i - 1; j >= 1; j--) {
            if (skipped(line[j])) continue
            if (indent(line[j]) == key - 2 && line[j] ~ /^ *- /) { first = j; break }
            if (indent(line[j]) != key) break
          }
        }
        last = NR
        for (j = i + 1; j <= NR; j++) {
          if (skipped(line[j])) continue
          if (indent(line[j]) < key) { last = j - 1; break }
        }
        with_at = 0
        for (j = first; j <= last; j++) {
          if (skipped(line[j])) continue
          text = line[j]
          level = indent(text)
          if (text ~ /^ *- /) { level += 2; sub(/^ *- /, "", text) } else sub(/^ */, "", text)
          if (level == key && text ~ /^with:[[:space:]]*(#.*)?$/) { with_at = j; break }
        }
        if (!with_at) {
          printf "bad\t%d\tthe step has no with: block, so setup-uv installs the latest uv\n", i
          continue
        }
        found = 0
        for (j = with_at + 1; j <= last; j++) {
          if (skipped(line[j])) continue
          if (indent(line[j]) <= key) break
          text = line[j]
          sub(/^ */, "", text)
          if (text ~ /^version:/) { found = 1; version = value_of(line[j]); break }
        }
        if (!found) {
          printf "bad\t%d\tthe with: block has no version: input, so setup-uv installs the latest uv\n", i
          continue
        }
        if (version !~ /^[0-9]+\.[0-9]+\.[0-9]+$/) {
          printf "bad\t%d\tversion \"%s\" is not an exact X.Y.Z version\n", i, version
          continue
        }
        printf "ok\t%d\t%s\n", i, version
      }
    }
  ' "$1"
}

# --- the parser, on samples --------------------------------------------------

samples="$(mktemp -d)"
trap 'rm -rf "$samples"' EXIT
readonly PIN="astral-sh/setup-uv@68559e99cc807c1eb7e9238fd43a15bba460eec2 # v10.3.3"

cat >"$samples/no-with.yml" <<EOF
    steps:
      - uses: $PIN

      - uses: actions/cache@55cc8345863c7cc4c66a329aec7e433d2d1c52a9 # v6.1.0
        with:
          version: 1.2.3
EOF
cat >"$samples/no-version.yml" <<EOF
    steps:
      - name: Install uv
        uses: $PIN
        with:
          enable-cache: "false"
      - run: uv --version
EOF
cat >"$samples/latest.yml" <<EOF
      - uses: $PIN
        with:
          version: latest
EOF
cat >"$samples/range.yml" <<EOF
      - uses: $PIN
        with:
          version: "0.13.x"
EOF
cat >"$samples/expression.yml" <<EOF
      - uses: $PIN
        with:
          version: \${{ env.UV_VERSION }}
EOF
cat >"$samples/good.yml" <<EOF
    steps:
      - name: Install uv
        uses: $PIN
        # the comment of the input
        with:
          enable-cache: "false"
          version: "0.13.10" # a trailing comment
    - uses: $PIN
      with:
        version: '0.13.10'
EOF

# sample NAME EXPECTED: the steps of sample NAME, their first fields and
# versions joined by spaces, must equal EXPECTED.
sample() {
  local got
  got="$(steps "$samples/$1" | awk -F '\t' '{ printf "%s%s", (NR > 1 ? " " : ""), ($1 == "ok" ? "ok:" $3 : $1) }')"
  [ "$got" = "$2" ] || fail "parser, sample $1: expected \"$2\", got \"$got\""
}

sample no-with.yml "bad"
sample no-version.yml "bad"
sample latest.yml "bad"
sample range.yml "bad"
sample expression.yml "bad"
sample good.yml "ok:0.13.10 ok:0.13.10"

# --- the files of CELIAN and of the blueprint ----------------------------------

celian_calls=0
blueprint_calls=0
versions=""
while IFS= read -r -d '' file; do
  grep -q -F -e "$ACTION" "$file" || continue
  name="${file#"$root"/}"
  read_calls=0
  while IFS="$(printf '\t')" read -r verdict at detail; do
    read_calls=$((read_calls + 1))
    case "$name" in
      "$BLUEPRINT_DIR"/*) blueprint_calls=$((blueprint_calls + 1)) ;;
      *) celian_calls=$((celian_calls + 1)) ;;
    esac
    if [ "$verdict" = "ok" ]; then
      versions="$versions$detail $name:$at"$'\n'
    else
      fail "$name:$at: $detail"
    fi
  done < <(steps "$file")
  [ "$read_calls" -gt 0 ] ||
    fail "$name names $ACTION in a form this test does not read: write it as a step, \"- uses: $ACTION<sha> # <tag>\""
done < <(find "$root/.github/workflows" "$root/.github/actions" "$root/$BLUEPRINT_DIR" -type f -print0)

[ "$celian_calls" -gt 0 ] ||
  fail "no call of setup-uv found in .github/workflows/ or .github/actions/: the search reads nothing"
[ "$blueprint_calls" -gt 0 ] ||
  fail "no call of setup-uv found in $BLUEPRINT_DIR/: the search reads nothing"

distinct="$(printf '%s' "$versions" | awk 'NF { print $1 }' | sort -u)"
if [ -n "$distinct" ] && [ "$(printf '%s\n' "$distinct" | wc -l)" -gt 1 ]; then
  fail "the calls of setup-uv hold different versions of uv, one is expected everywhere:
$(printf '%s' "$versions" | sort)"
fi

if [ "$failures" -gt 0 ]; then
  printf '%s failure(s).\n' "$failures"
  exit 1
fi
printf 'setup-uv-version-test: %s call(s) in CELIAN and %s in the blueprint, all on uv %s.\n' \
  "$celian_calls" "$blueprint_calls" "$distinct"
