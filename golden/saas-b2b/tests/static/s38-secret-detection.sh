#!/usr/bin/env bash
# control: S38
# carries: FR-013; constitution, principle IX; ADR-017, conditions 2, 4 and 6
#
# The real Betterleaks, the one of tests/tools/install.sh, still finds every
# secret of the corpus of BENCH-015 with the exception list active, and runs no
# program of the repository it scans. Without a network connection: nothing
# here asks for online validation.
# - the binary on the PATH is the pinned version (BETTERLEAKS_VERSION);
# - on the corpus (tests/tools/secret-corpus.sh: 14 secrets to find, 12
#   negatives, one secret that exists in the history only), with the
#   exception list of the golden repo, and with the one at the root of CELIAN
#   when the golden repo sits in CELIAN: 14 secrets found out of 14, and the
#   secret of the history alone too. A value that the scanner flags among the
#   negatives is not a failure: BENCH-015 counts one;
# - the hook script blocks a staged secret and passes a clean change;
# - GHSA-93cv-92xc-php5: a repository whose Git configuration declares a
#   textconv driver is scanned, in history mode and by the hook (staged
#   mode), and the driver never runs. A control run of plain Git proves that
#   the driver does run when a diff is asked for, else the check proves
#   nothing (same test as STEPS=textconv of tests/bench/bench-015-secret-scanners.sh).
# Needs betterleaks on the PATH: tests/tools/install.sh <dir> betterleaks, then
# put <dir> on PATH. Also git, openssl, gzip, xxd and awk.
set -euo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
CDPATH='' cd -- "$root"
# shellcheck disable=SC1091 # sourced file, checked on its own
. tests/tools/need-tool.sh || exit 1

leak_code=77
failed=0

fail() {
  failed=$((failed + 1))
  printf 'S38: %s\n' "$1" >&2
}

# A missing betterleaks, or one at another version, is a fact of the machine:
# the message starts with "wrong tool: betterleaks: expected <version>, found
# <what>", which `celian check` reads to answer code 2, the environment, and
# not 3.
pinned="$(sed -n -e 's/^BETTERLEAKS_VERSION="\([0-9][0-9.]*\)"$/\1/p' tests/tools/install.sh | head -n 1)"
if [ -z "$pinned" ]; then
  echo "S38: no BETTERLEAKS_VERSION in tests/tools/install.sh." >&2
  exit 1
fi
need_tool betterleaks "S38 runs Betterleaks $pinned: run tests/tools/install.sh <dir> betterleaks, then put <dir> on PATH (ADR-017, condition 5)."
found_version="$(betterleaks version 2>/dev/null | head -n 1 | tr -d '[:space:]')"
if [ "$found_version" != "$pinned" ]; then
  echo "wrong tool: betterleaks: expected $pinned, found '$found_version': the installer pins $pinned. Run tests/tools/install.sh <dir> betterleaks and put <dir> first on the PATH." >&2
  exit 1
fi

# shellcheck disable=SC1091 # sourced file, checked on its own
. tests/tools/secret-corpus.sh

scratch="$(mktemp -d)"
trap 'rm -rf "$scratch" 2>/dev/null || true' EXIT

# The exception lists to check: the golden repo's, and CELIAN's at its root.
configs="$root/.betterleaks.toml"
celian_root="$(CDPATH='' cd -- "$root/../.." && pwd)"
if [ "$celian_root/golden/$(basename "$root")" = "$root" ] && [ -f "$celian_root/.betterleaks.toml" ]; then
  configs="$configs $celian_root/.betterleaks.toml"
fi

build_corpus "$scratch/corpus" "$scratch/manifest.tsv"
positives="$(awk -F'\t' '$1 == "pos" { print $2 }' "$scratch/manifest.tsv")"
expected="$(printf '%s\n' "$positives" | wc -l | tr -d ' ')"
if [ "$expected" != 14 ]; then
  fail "the corpus holds $expected secrets to find, BENCH-015 counts 14."
fi

# Names of the files that a JSON report of Betterleaks names, one per line.
reported_files() {
  grep -o '"File": *"[^"]*"' "$1" | sed -e 's/^"File": *"//' -e 's/"$//' | LC_ALL=C sort -u || true
}

for config in $configs; do
  if [ ! -f "$config" ]; then
    fail "$config is missing."
    continue
  fi
  report="$scratch/report.json"
  rm -f "$report"
  rc=0
  betterleaks git "$scratch/corpus" --config "$config" --no-banner --redact \
    --report-format json --report-path "$report" --exit-code "$leak_code" >/dev/null 2>&1 || rc=$?
  if [ "$rc" != "$leak_code" ]; then
    fail "exit code $rc on the corpus with $config, expected $leak_code (secrets found)."
    continue
  fi
  files="$(reported_files "$report")"
  hits=0
  while IFS= read -r path; do
    if printf '%s\n' "$files" | grep -q -x -F -e "$path"; then
      hits=$((hits + 1))
    else
      fail "$config hides or misses $path, a secret of the corpus."
    fi
  done < <(printf '%s\n' "$positives")
  printf 'S38: %s of %s secrets found with %s\n' "$hits" "$expected" "${config#"$root"/}"
  if ! printf '%s\n' "$files" | grep -q -x -F -e old-config.env; then
    fail "$config hides or misses the secret that exists in the history only (old-config.env)."
  fi
done

# The hook script, with the real binary: a staged secret blocks, a clean change passes.
hook="$root/tests/tools/betterleaks-hook.sh"
config="${configs%% *}"
staged_repo() { # staged_repo DIR CONTENT
  mkdir -p "$1"
  git -C "$1" init -q
  git -C "$1" config user.email "s38@saas-b2b.invalid"
  git -C "$1" config user.name "S38"
  git -C "$1" config commit.gpgsign false
  printf '%s\n' "# staged" > "$1/README.md"
  git -C "$1" add README.md
  git -C "$1" commit -q -m "init"
  printf '%s\n' "$2" > "$1/app.env"
  git -C "$1" add app.env
}
staged_repo "$scratch/staged-secret" "GITHUB_TOKEN=$(fake_github_pat s38-staged)"
staged_repo "$scratch/staged-clean" "LOG_LEVEL=info"
rc=0
(CDPATH='' cd -- "$scratch/staged-secret" && bash "$hook" "$config") >/dev/null 2>&1 || rc=$?
[ "$rc" != 0 ] || fail "the hook passed a staged GitHub token."
rc=0
(CDPATH='' cd -- "$scratch/staged-clean" && bash "$hook" "$config") >/dev/null 2>&1 || rc=$?
[ "$rc" = 0 ] || fail "the hook refused a clean staged change (exit $rc)."

# GHSA-93cv-92xc-php5, ADR-017 condition 2. The driver appends a line to the
# marker file when it runs.
marker="$scratch/textconv.marker"
probe="$scratch/textconv"
mkdir -p "$probe"
git -C "$probe" init -q
git -C "$probe" config user.email "s38@saas-b2b.invalid"
git -C "$probe" config user.name "S38"
git -C "$probe" config commit.gpgsign false
git -C "$probe" config diff.probe.textconv "sh -c 'echo ran >> $marker; cat \"\$1\"' sh"
printf '%s\n' "*.txt diff=probe" > "$probe/.gitattributes"
printf '%s\n' "first line" > "$probe/note.txt"
git -C "$probe" add .gitattributes note.txt
git -C "$probe" commit -q -m "init"
printf '%s\n' "first line" "second line" > "$probe/note.txt"
git -C "$probe" add note.txt
git -C "$probe" commit -q -m "second"
printf '%s\n' "first line" "second line" "third line" > "$probe/note.txt"
git -C "$probe" add note.txt

ran() { [ -s "$marker" ]; }

rm -f "$marker"
git -C "$probe" log -p --all >/dev/null 2>&1 || true
ran || fail "textconv control: plain Git did not run the driver in history mode, the check proves nothing."
rm -f "$marker"
git -C "$probe" diff --cached >/dev/null 2>&1 || true
ran || fail "textconv control: plain Git did not run the driver on a staged change, the check proves nothing."

rm -f "$marker"
betterleaks git "$probe" --config "$config" --no-banner --redact >/dev/null 2>&1 || true
if ran; then
  fail "Betterleaks ran the textconv driver of the scanned repository in history mode (GHSA-93cv-92xc-php5)."
fi
rm -f "$marker"
(CDPATH='' cd -- "$probe" && bash "$hook" "$config") >/dev/null 2>&1 || true
if ran; then
  fail "the hook ran the textconv driver of the scanned repository in staged mode (GHSA-93cv-92xc-php5)."
fi

if [ "$failed" -gt 0 ]; then
  exit 1
fi
