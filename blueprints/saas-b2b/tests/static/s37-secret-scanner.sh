#!/usr/bin/env bash
# control: S37
# carries: FR-013; constitution, principle IX; ADR-017, conditions 2, 3, 4, 5 and 6
#
# The secret scanner is Betterleaks, pinned, verified, offline and scoped.
# Gitleaks is gone; nothing asks Betterleaks to check a secret with its
# provider; the exceptions name a file and a rule. Without argument, checks:
# - the pre-commit hook, the workflow secrets.yml (job "secrets (full
#   history)"), the exception list .betterleaks.toml, the installer
#   tests/tools/install.sh and the hook script tests/tools/betterleaks-hook.sh
#   of the golden repo;
# - when the golden repo sits in CELIAN, at golden/<name>/, the same files at
#   the root of CELIAN (the hook script is the one of the golden repo);
# - the hook script itself, run against a fake betterleaks: it refuses
#   BETTERLEAKS_VALIDATE, BETTERLEAKS_ANALYZE, a version below 1.10.0
#   (GHSA-93cv-92xc-php5), a version 2 and a missing binary, and it blocks a
#   commit when the scan finds something.
# Arguments, if given, replace the default list: each file is checked by its
# name, as the failing cases of tests/static/s37-cases/ are: *.toml is an
# exception list, precommit-*.txt a pre-commit configuration, workflow-*.txt
# the secrets workflow, install-*.txt the installer, verify-*.txt the script that
# checks the signature, hook-*.txt the hook
# script, any other file the rules that hold everywhere.
# S38 runs the real binary on the corpus of BENCH-015.
set -euo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"

problems=0
default_run=0
min_version="1.10.0"

report() {
  problems=$((problems + 1))
  printf '%s:%s: %s\n' "$1" "$2" "$3"
}

# Prints "<line number>:<text>" for each line of $1, comments removed.
code_lines() {
  sed -e 's/^[[:space:]]*#.*$//' -e 's/[[:space:]]#.*$//' "$1" | grep -n -v '^[[:space:]]*$' || true
}

# Prints "<line number>:<text>" for each code line of $1 whose text matches the
# extended regex $2, case ignored. The regex is read from the environment, so
# that awk does not interpret its backslashes.
matching_lines() {
  code_lines "$1" | RE="$2" awk '{
    i = index($0, ":")
    text = substr($0, i + 1)
    if (tolower(text) ~ tolower(ENVIRON["RE"])) print
  }'
}

# Reports every code line of $1 that matches the extended regex $2, under the
# message $3.
forbid() {
  local file="$1" regex="$2" message="$3" entry number text
  while IFS= read -r entry; do
    number="${entry%%:*}"
    text="${entry#*:}"
    report "$file" "$number" "$message: ${text#"${text%%[![:space:]]*}"}"
  done < <(matching_lines "$file" "$regex")
}

# Reports $3 unless some code line of $1 matches the extended regex $2.
require() {
  if [ -z "$(matching_lines "$1" "$2")" ]; then
    report "$1" 0 "$3"
  fi
}

# True when version $1 (x.y.z) is at least $2 (x.y.z).
version_at_least() {
  awk -v have="$1" -v want="$2" 'BEGIN {
    split(have, h, "."); split(want, w, ".")
    for (i = 1; i <= 3; i++) {
      if (h[i] + 0 > w[i] + 0) exit 0
      if (h[i] + 0 < w[i] + 0) exit 1
    }
    exit 0
  }'
}

# Value of a line NAME="x.y.z" of file $1, or nothing.
pinned_version() {
  sed -n -e "s/^$2=\"\\([0-9][0-9.]*\\)\"\$/\\1/p" "$1" | head -n 1
}

# The rules that hold in every file that runs or configures the scanner.
check_generic() {
  local file="$1"
  forbid "$file" "gitleaks" \
    "gitleaks is replaced by Betterleaks (ADR-017)"
  forbid "$file" "(^|[[:space:]])--validat(e|ion)([=[:space:]]|\$)|--validation-[a-z-]+|(^|[[:space:]])--analy[sz]e([=[:space:]]|\$)|betterleaks[[:space:]]+(validate|analy[sz]e)([[:space:]]|\$)" \
    "online validation is never asked, it sends the secret to its provider (ADR-017, condition 3)"
  forbid "$file" "betterleaks.*[[:space:]]-[va]([[:space:]]|\$)" \
    "short flag -v or -a: validation or analysis in Betterleaks 2 (ADR-017, condition 3); write --verbose"
  case "$file" in
    */betterleaks-hook.sh | */hook-*.txt) ;;
    *)
      forbid "$file" "BETTERLEAKS_(VALIDATE|ANALY[SZ]E)" \
        "variable that turns online validation on (ADR-017, condition 3)"
      ;;
  esac
  forbid "$file" "--(disable|enable|isolate)-rule|--baseline-path|betterleaks.*[[:space:]]-(dr|ir|b)[[:space:]]" \
    "a rule switched off or a baseline: exceptions are written in .betterleaks.toml, by file and rule (ADR-017, condition 6)"
  forbid "$file" "--trust-local-git-config|--unsafe-auto-load-config" \
    "the scanned repository must not load its own configuration (GHSA-93cv-92xc-php5)"
}

# The exception list: default rules kept, each exception names one file and one
# rule, no global switch.
check_toml() {
  local file="$1" out
  require "$file" '^[[:space:]]*useDefault[[:space:]]*=[[:space:]]*true' \
    "no 'useDefault = true' under [extend]: the default rules would be dropped (ADR-017, condition 6)"
  forbid "$file" "^\\[allowlist\\]|disabledRules|^[[:space:]]*(regexes|stopwords|commits|condition)[[:space:]]*=" \
    "global exception: an exception names a file in paths and a rule in targetRules (ADR-017, condition 6)"
  out="$(awk '
    function finish() {
      if (!inblock) return
      if (!has_rules) print start ": [[allowlists]] without targetRules (ADR-017, condition 6)"
      if (!has_paths) print start ": [[allowlists]] without paths (ADR-017, condition 6)"
      inblock = 0
    }
    {
      line = $0
      if (line ~ /^[[:space:]]*#/) next
      if (line ~ /^\[\[allowlists\]\]/) { finish(); inblock = 1; start = NR; has_rules = 0; has_paths = 0; next }
      if (line ~ /^\[/) { finish(); next }
      if (!inblock) next
      if (line ~ /^targetRules[[:space:]]*=/) {
        if (line ~ /^targetRules[[:space:]]*=[[:space:]]*\[[[:space:]]*"[a-z0-9-]+"([[:space:]]*,[[:space:]]*"[a-z0-9-]+")*[[:space:]]*\][[:space:]]*$/) has_rules = 1
        else print NR ": targetRules must list rule ids on one line, between double quotes: " line
      }
      if (line ~ /^paths[[:space:]]*=/) {
        rest = line
        sub(/^paths[[:space:]]*=[[:space:]]*\[/, "", rest)
        sub(/\][[:space:]]*$/, "", rest)
        n = split(rest, parts, /\047\047\047[[:space:]]*,[[:space:]]*\047\047\047/)
        ok = (rest ~ /^\047\047\047.*\047\047\047$/)
        for (i = 1; i <= n && ok; i++) {
          p = parts[i]
          sub(/^\047\047\047/, "", p)
          sub(/\047\047\047$/, "", p)
          # Literal characters only, so a Copier conditional folder can be named
          # in full. ".", "{" and "}" must always be escaped: a bare dot or a
          # quantifier such as .{20} would match more than one file name. Once
          # the escaped ones are removed, any other backslash is refused.
          rest_p = p
          gsub(/\\[.{}]/, "", rest_p)
          if (rest_p !~ /^\^[A-Za-z0-9_\/% \047=-]+\$$/) ok = 0
        }
        if (ok) has_paths = 1
        else print NR ": paths must be one file each, a regex of the form ^dir/file\\.ext$ in triple single quotes, no wildcard: " line
      }
    }
    END { finish() }
  ' "$file")"
  while IFS= read -r line; do
    [ -n "$line" ] || continue
    report "$file" "${line%%:*}" "${line#*: }"
  done < <(printf '%s\n' "$out")
}

check_precommit() {
  local file="$1"
  require "$file" 'betterleaks-hook\.sh' \
    "no hook runs tests/tools/betterleaks-hook.sh: the secret scan of staged changes is missing (principle IX)"
  require "$file" 'language:[[:space:]]*system' \
    "the Betterleaks hook is not 'language: system': the verified binary of install.sh is the one that runs (ADR-017, question 1)"
  forbid "$file" "github\\.com/betterleaks/" \
    "the upstream hook builds the module on the machine, without a checked sum (ADR-017, conditions 4 and 5)"
}

check_workflow() {
  local file="$1"
  require "$file" 'name:[[:space:]]*secrets \(full history\)' \
    "the job is not named 'secrets (full history)': the ruleset requires that check"
  require "$file" 'fetch-depth:[[:space:]]*0' \
    "no 'fetch-depth: 0': the scan would not see the whole history (principle IX)"
  require "$file" 'tests/tools/install\.sh.*[[:space:]]betterleaks([[:space:]]|$)' \
    "Betterleaks is not installed by tests/tools/install.sh, which checks its sum and its signature (ADR-017, conditions 4 and 5)"
  require "$file" 'betterleaks git .*--config [^[:space:]]*\.betterleaks\.toml' \
    "the history scan does not run 'betterleaks git' with --config .betterleaks.toml"
  require "$file" 'betterleaks git .*--redact' \
    "the history scan does not redact what it finds"
  forbid "$file" "docker[[:space:]]+run|docker://" \
    "a container image of the scanner: Renovate cannot date ghcr.io, the binary is the way (ADR-017, condition 5)"
}

check_install() {
  local file="$1" version
  local defaults
  # The tools that install.sh installs without a name: the ones of task check, as
  # before ADR-017. Betterleaks and cosign come by name, in the jobs and hooks that
  # scan for secrets, and every other job downloads nothing more.
  defaults="$(sed -n -e 's/^  tools=" \(.*\) "$/\1/p' "$file" | head -n 1)"
  if [ -z "$defaults" ]; then
    report "$file" 0 "no default tool list (the indented tools=\" ... \" line): the default install cannot be checked"
  elif printf '%s\n' "$defaults" | grep -q -E -e '(^| )(betterleaks|cosign)( |$)'; then
    report "$file" 0 "the default install holds Betterleaks or cosign (${defaults}): they install by name only, so that no other job downloads them"
  fi
  version="$(pinned_version "$file" BETTERLEAKS_VERSION)"
  if [ -z "$version" ]; then
    report "$file" 0 "no BETTERLEAKS_VERSION=\"x.y.z\" line (ADR-017, condition 5)"
  elif ! version_at_least "$version" "$min_version"; then
    report "$file" 0 "BETTERLEAKS_VERSION $version is below $min_version, which fixes GHSA-93cv-92xc-php5 (ADR-017, condition 2)"
  fi
  if [ -z "$(pinned_version "$file" COSIGN_VERSION)" ]; then
    report "$file" 0 "no COSIGN_VERSION=\"x.y.z\" line: the job that verifies the signature installs cosign by name (ADR-017, condition 4)"
  fi
  # The signature is checked once, when the version is pinned, on the files kept
  # in the repository (verify-betterleaks-signature.sh). Each run checks the sum
  # of the archive against those files, and downloads nothing else.
  # shellcheck disable=SC2016 # a regular expression: the $ stays as written
  require "$file" 'betterleaks-v\$BETTERLEAKS_VERSION-checksums\.txt' \
    "install.sh does not read the checksums.txt kept in the repository, betterleaks-v<version>-checksums.txt (ADR-017, Complément du 2026-12-01)"
  forbid "$file" "verify-blob|releases/download/[^ ]*checksums" \
    "the signature is checked at pinning, not at each run, and checksums.txt is not downloaded (ADR-017, Complément du 2026-12-01)"
}

# The script that checks, at pinning, the signature of the checksums kept in the
# repository.
check_verify() {
  local file="$1"
  require "$file" 'verify-blob' \
    "no 'cosign verify-blob': the signature of checksums.txt is not checked (ADR-017, condition 4)"
  require "$file" '--bundle' \
    "cosign verify-blob without --bundle (ADR-017, condition 4)"
  require "$file" '--certificate-identity[ =]' \
    "cosign verify-blob without --certificate-identity: any signer would pass (ADR-017, condition 4)"
  require "$file" '--certificate-oidc-issuer[ =]' \
    "cosign verify-blob without --certificate-oidc-issuer: any issuer would pass (ADR-017, condition 4)"
  forbid "$file" "--certificate-identity-regexp|--certificate-oidc-issuer-regexp|--insecure-ignore" \
    "a pattern or a switch that weakens the check of the signer (ADR-017, condition 4)"
}

# Sum of file $1.
sum_of() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | awk '{ print $1 }'
  else
    shasum -a 256 "$1" | awk '{ print $1 }'
  fi
}

# The checksums and the bundle kept for the pinned version: both are there, both
# are in SHA256SUMS with their own sum, and the archive lines of the kept
# checksums.txt are those of SHA256SUMS (ADR-017, Complément du 2026-12-01).
check_kept_checksums() {
  local tools="$1" version sums kept bundle name want have archive line suffix
  version="$(pinned_version "$tools/install.sh" BETTERLEAKS_VERSION)"
  [ -n "$version" ] || return 0
  sums="$tools/SHA256SUMS"
  kept="$tools/betterleaks-v$version-checksums.txt"
  bundle="$kept.sigstore.json"
  for name in "$kept" "$bundle"; do
    if [ ! -f "$name" ]; then
      report "$name" 0 "missing: the checksums and the signature bundle of Betterleaks $version are kept in the repository (ADR-017, Complément du 2026-12-01)"
      return 0
    fi
    suffix="${name##*/}"
    suffix="${suffix#betterleaks-v"$version"-}"
    want="$(awk -v key="betterleaks/betterleaks/v$version/$suffix" '$2 == key { print $1 }' "$sums")"
    have="$(sum_of "$name")"
    if [ -z "$want" ]; then
      report "$sums" 0 "no line for ${name##*/}: key betterleaks/betterleaks/v$version/$suffix"
    elif [ "$want" != "$have" ]; then
      report "$name" 0 "its sum is $have, SHA256SUMS holds $want"
    fi
  done
  # Each archive of SHA256SUMS is also a line of the kept checksums.txt, with the same sum.
  while IFS= read -r line; do
    archive="${line#* }"
    archive="${archive##*/}"
    want="${line%% *}"
    have="$(awk -v name="$archive" '$2 == name { print $1 }' "$kept")"
    if [ "$want" != "$have" ]; then
      report "$kept" 0 "$archive: SHA256SUMS holds $want, the kept checksums.txt holds ${have:-nothing}"
    fi
  done < <(grep -E -e "[[:space:]]betterleaks/betterleaks/v$version/betterleaks_" "$sums")
}

check_hook() {
  local file="$1" version
  version="$(pinned_version "$file" BETTERLEAKS_MIN_VERSION)"
  if [ -z "$version" ]; then
    report "$file" 0 "no BETTERLEAKS_MIN_VERSION=\"x.y.z\" line (ADR-017, condition 2)"
  elif ! version_at_least "$version" "$min_version"; then
    report "$file" 0 "BETTERLEAKS_MIN_VERSION $version is below $min_version (ADR-017, condition 2)"
  fi
  require "$file" 'git .*--staged' \
    "the hook does not scan the staged changes"
  require "$file" '--config' \
    "the hook does not pass --config: it would read no exception list, or the one of the repository it scans"
}

# Rules by kind of file, from the name of the file.
check_file() {
  local file="$1" base
  if [ ! -f "$file" ]; then
    report "$file" 0 "file not found"
    return 0
  fi
  base="${file##*/}"
  case "$base" in
    *.toml) check_toml "$file" ;;
    precommit-*.txt | .pre-commit-config.yaml) check_precommit "$file"; check_generic "$file" ;;
    workflow-*.txt | secrets.yml) check_workflow "$file"; check_generic "$file" ;;
    install-*.txt | install.sh) check_install "$file"; check_generic "$file" ;;
    hook-*.txt | betterleaks-hook.sh) check_hook "$file"; check_generic "$file" ;;
    verify-*.txt | verify-betterleaks-signature.sh) check_verify "$file"; check_generic "$file" ;;
    *) check_generic "$file" ;;
  esac
}

# The hook script against a fake betterleaks. The fake prints $FAKE_VERSION for
# `version`, appends its arguments to $FAKE_LOG for anything else, and exits
# with $FAKE_EXIT.
check_hook_behaviour() {
  local hook="$1" config="$2" scratch fakebin log out rc
  scratch="$(mktemp -d)"
  fakebin="$scratch/bin"
  log="$scratch/calls.log"
  mkdir -p "$fakebin" "$scratch/empty"
  # shellcheck disable=SC2016 # the lines expand when the fake runs, not here
  printf '%s\n' \
    '#!/bin/sh' \
    'if [ "$1" = version ]; then echo "$FAKE_VERSION"; exit 0; fi' \
    'echo "$*" >> "$FAKE_LOG"' \
    'exit "${FAKE_EXIT:-0}"' > "$fakebin/betterleaks"
  chmod 0755 "$fakebin/betterleaks"

  # run_hook <label> <expect: pass|refuse> <version> <exit> [NAME=value ...]
  run_hook() {
    local label="$1" expect="$2" version="$3" fake_exit="$4" path_value="$fakebin:$PATH"
    shift 4
    : > "$log"
    rc=0
    out="$(CDPATH='' cd -- "$scratch/empty" && env "$@" PATH="$path_value" FAKE_VERSION="$version" FAKE_EXIT="$fake_exit" \
      FAKE_LOG="$log" bash "$hook" "$config" 2>&1)" || rc=$?
    case "$expect" in
      pass)
        [ "$rc" = 0 ] || report "$hook" 0 "$label: exit $rc, expected the hook to pass: $out"
        ;;
      block)
        [ "$rc" != 0 ] || report "$hook" 0 "$label: the hook passed although the scan found something"
        ;;
      refuse)
        [ "$rc" != 0 ] || report "$hook" 0 "$label: the hook passed, expected a refusal (ADR-017)"
        [ ! -s "$log" ] || report "$hook" 0 "$label: the scanner was called before the refusal"
        ;;
    esac
  }

  # The config path is given relative to the repository root: the fake runs in
  # an empty directory, so give the hook a config that exists there.
  : > "$scratch/empty/.betterleaks.toml"
  config=".betterleaks.toml"

  run_hook "normal run" pass 1.10.1 0 A=1
  if [ -s "$log" ]; then
    grep -q -e 'git' "$log" || report "$hook" 0 "normal run: the scanner was not called with 'git'"
    grep -q -e '--staged' "$log" || report "$hook" 0 "normal run: no --staged"
    grep -q -e "--config $config" "$log" || report "$hook" 0 "normal run: no --config $config"
    if grep -q -E -e '--validat|--analy|-v( |$)|-a( |$)' "$log"; then
      report "$hook" 0 "normal run: the scanner got a validation flag: $(cat "$log")"
    fi
  else
    report "$hook" 0 "normal run: the scanner was never called"
  fi
  run_hook "a finding" block 1.10.1 1 A=1
  run_hook "BETTERLEAKS_VALIDATE=true" refuse 1.10.1 0 BETTERLEAKS_VALIDATE=true
  run_hook "BETTERLEAKS_VALIDATE=false" refuse 1.10.1 0 BETTERLEAKS_VALIDATE=false
  run_hook "BETTERLEAKS_ANALYZE=true" refuse 1.10.1 0 BETTERLEAKS_ANALYZE=true
  run_hook "version 1.9.9" refuse 1.9.9 0 A=1
  run_hook "version 2.0.0-rc.16" refuse 2.0.0-rc.16 0 A=1
  run_hook "version 2.0.0" refuse 2.0.0 0 A=1
  run_hook "version 1.10.0" pass 1.10.0 0 A=1

  # No betterleaks on the path at all.
  rc=0
  out="$(CDPATH='' cd -- "$scratch/empty" && env PATH="/usr/bin:/bin" bash "$hook" "$config" 2>&1)" || rc=$?
  if [ "$rc" = 0 ]; then
    report "$hook" 0 "no binary: the hook passed, expected a refusal"
  fi
  rm -rf "$scratch"
}

if [ "$#" -eq 0 ]; then
  default_run=1
  set --
  for file in "$root/.pre-commit-config.yaml" "$root/.github/workflows/secrets.yml" "$root/.betterleaks.toml" \
    "$root/tests/tools/install.sh" "$root/tests/tools/betterleaks-hook.sh" \
    "$root/tests/tools/verify-betterleaks-signature.sh"; do
    set -- "$@" "$file"
  done
  celian_root="$(CDPATH='' cd -- "$root/../.." && pwd)"
  if [ "$celian_root/golden/$(basename "$root")" = "$root" ] && [ -d "$celian_root/.github/workflows" ]; then
    for file in "$celian_root/.pre-commit-config.yaml" "$celian_root/.github/workflows/secrets.yml" \
      "$celian_root/.betterleaks.toml"; do
      set -- "$@" "$file"
    done
    # Every other workflow and script of CELIAN that could run the scanner.
    for file in "$celian_root"/.github/workflows/*.yml "$celian_root"/scripts/*/*.sh; do
      case "${file##*/}" in
        secrets.yml) ;;
        *) [ -f "$file" ] && set -- "$@" "$file" ;;
      esac
    done
  fi
  # The workflows and scripts of the golden repo, apart from the files above.
  for file in "$root"/.github/workflows/*.yml "$root"/tests/tools/check-renovate*.sh; do
    case "${file##*/}" in
      secrets.yml) ;;
      *) [ -f "$file" ] && set -- "$@" "$file" ;;
    esac
  done
fi

for file in "$@"; do
  check_file "$file"
done

if [ "$default_run" -eq 1 ]; then
  check_kept_checksums "$root/tests/tools"
  hook="$root/tests/tools/betterleaks-hook.sh"
  if [ -f "$hook" ]; then
    check_hook_behaviour "$hook" ".betterleaks.toml"
  fi
  # Each failing case is run through this script alone: it must fail, and its
  # output must hold the text of the case's "# expect:" line.
  cases="$root/tests/static/s37-cases"
  found=0
  for case_file in "$cases"/*.txt "$cases"/*.toml; do
    [ -f "$case_file" ] || continue
    case "${case_file##*/}" in accept-*) continue ;; esac
    found=$((found + 1))
    expect="$(awk -v key='# expect: ' 'NR > 10 { exit } index($0, key) == 1 { print substr($0, length(key) + 1); exit }' "$case_file")"
    if [ -z "$expect" ]; then
      report "$case_file" 0 "no '# expect:' line"
    elif out="$(bash "${BASH_SOURCE[0]}" "$case_file" 2>&1)"; then
      report "$case_file" 0 "accepted, yet it is a failing case: $expect"
    elif ! printf '%s\n' "$out" | grep -F -q -e "$expect"; then
      report "$case_file" 0 "refused, but no message holds: $expect"
    fi
  done
  if [ "$found" -eq 0 ]; then
    report "$cases" 0 "holds no failing case"
  fi
  # Each accept-*.toml is a good exception list: this script must take it.
  for case_file in "$cases"/accept-*.toml; do
    [ -f "$case_file" ] || continue
    if ! out="$(bash "${BASH_SOURCE[0]}" "$case_file" 2>&1)"; then
      report "$case_file" 0 "refused, yet it is an accepted case: $(printf "%s\n" "$out" | head -n 1)"
    fi
  done
fi

if [ "$problems" -gt 0 ]; then
  exit 1
fi
