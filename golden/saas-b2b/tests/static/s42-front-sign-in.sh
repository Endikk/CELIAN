#!/usr/bin/env bash
# control: AU33
# carries: FR-009; ADR-019, conditions 1, 10 and 11
#
# The sign-in of the front, as the sources and the image say it (spec 001, T174):
# - AU32: the common code of the front (the interface, the gate, the client of
#   the API, the choice of the build) names no Keycloak, no realm and no SDK of a
#   target; one build argument, AUTH_IMPL, picks the sign-in of the image, and
#   only src/auth/build.ts reads it and loads src/auth/oidc.ts and src/auth/none.ts;
# - AU33: nothing in src/ turns PKCE off (the setting that the library offers is
#   named nowhere in the sources) nor asks for an implicit flow, and the library
#   is pinned to one exact version;
# - AU34: nginx.conf serves the front with a Content-Security-Policy whose
#   default source is the origin, with no unsafe-inline, no unsafe-eval, no
#   wildcard and no other host, because a token in the memory of the page is
#   read by any script that runs in it.
# Runs on the front of the golden repo, then on copies that break each rule,
# which it must refuse. Usage: s42-front-sign-in.sh [front folder].
set -euo pipefail

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(CDPATH='' cd -- "$here/../.." && pwd)"

# The words that tie a file to one target: Keycloak, its realm path, the SDK of
# Google, the library of the sign-in.
target_words='keycloak|/realms|googleapis|firebase|oidc-client'
# Each build setting name is split so that this file does not match itself.
pkce_off='disable''PKCE'

# check <front folder>: prints one line per breach, nothing when the front holds.
check() {
  local front="$1" file
  local src="$front/src"
  [ -d "$src/auth" ] || { echo "AU32: $src/auth is missing: the sign-in interface lives there (ADR-019)."; return 0; }

  for file in types.ts session.ts pick.ts AuthGate.tsx; do
    if grep -q -i -E -e "$target_words" "$src/auth/$file" 2>/dev/null; then
      echo "AU32: src/auth/$file names a target (keycloak, realms, an SDK or the sign-in library): the common code stays neutral."
    fi
  done
  if grep -q -i -E -e "$target_words" "$src/api.ts"; then
    echo "AU32: src/api.ts names a target: the client of the API stays neutral."
  fi
  local readers
  readers="$(grep -l -E -e "VITE_AUTH_IMPL" -r "$src" | grep -c -v -E '/env\.d\.ts$' || true)"
  if [ "$readers" != "1" ] ||
    ! grep -q "VITE_AUTH_IMPL" "$src/auth/build.ts"; then
    echo "AU32: VITE_AUTH_IMPL must be read by src/auth/build.ts alone."
  fi
  for file in $(grep -l -E -e 'import\(["'"'"'`]\./(oidc|none)' -r "$src" || true); do
    [ "$file" = "$src/auth/build.ts" ] || echo "AU32: ${file#"$front"/} loads an implementation: only src/auth/build.ts picks one."
  done
  if ! grep -q -E '^ARG AUTH_IMPL=' "$front/Dockerfile" || ! grep -q -E '^ENV VITE_AUTH_IMPL=\$\{AUTH_IMPL\}' "$front/Dockerfile"; then
    echo "AU32: the Dockerfile of the front must take AUTH_IMPL as a build argument and give it to the build as VITE_AUTH_IMPL."
  fi

  if grep -r -n -i -e "$pkce_off" "$src" >/dev/null 2>&1; then
    echo "AU33: a source of src/ names the setting that turns PKCE off."
  fi
  if grep -r -n -E -e "response_type[\"']?[[:space:]]*[:=][[:space:]]*[\"'][^\"']*(token|id_token)" "$src" >/dev/null 2>&1; then
    echo "AU33: a source of src/ asks for an implicit flow (a response_type with token)."
  fi
  if grep -r -n -E -e "code_challenge_method[\"']?[[:space:]]*[:=][[:space:]]*[\"']plain" "$src" >/dev/null 2>&1; then
    echo "AU33: a source of src/ asks for a plain challenge."
  fi
  if ! grep -q -E '"oidc-client-ts": "[0-9]+\.[0-9]+\.[0-9]+"' "$front/package.json"; then
    echo "AU33: package.json must pin oidc-client-ts to one exact version (no range)."
  fi

  local csp
  csp="$(grep -h -i -E 'add_header[[:space:]]+Content-Security-Policy' "$front/nginx.conf" || true)"
  if [ -z "$csp" ]; then
    echo "AU34: nginx.conf sets no Content-Security-Policy."
    return 0
  fi
  case "$csp" in
    *"default-src 'self'"*) ;;
    *) echo "AU34: the Content-Security-Policy has no default-src 'self'." ;;
  esac
  case "$csp" in
    *unsafe-inline* | *unsafe-eval*) echo "AU34: the Content-Security-Policy allows unsafe-inline or unsafe-eval." ;;
  esac
  if printf '%s' "$csp" | grep -q -E "(^|[ ;\"])(\*|https?:|data:|blob:)"; then
    echo "AU34: the Content-Security-Policy opens a source other than the origin."
  fi
  if printf '%s' "$csp" | grep -q -E "(script-src|connect-src)[^;\"]*(http|\*)"; then
    echo "AU34: script-src and connect-src must stay on the origin."
  fi
}

front="${1:-$root/src/front}"
found="$(check "$front")"
if [ -n "$found" ]; then
  printf '%s\n' "$found" >&2
  exit 1
fi

# The rules refuse what they say. A case that keeps the front as it is and one
# thing broken must give the breach it names; an unbroken copy gives none.
if [ "$#" -eq 0 ]; then
  work="$(mktemp -d)"
  trap 'rm -rf "${work:?}"' EXIT
  cases=0
  failures=0

  # case <name> <expected breach prefix> <shell snippet run in the copy>
  case_of() {
    local name="$1" want="$2" mutate="$3" copy out
    copy="$work/$name"
    cases=$((cases + 1))
    mkdir "$copy"
    cp -R "$front/src" "$front/Dockerfile" "$front/package.json" "$front/nginx.conf" "$copy/"
    (CDPATH='' cd -- "$copy" && eval "$mutate")
    out="$(check "$copy")"
    if [ -z "$want" ]; then
      [ -z "$out" ] || { failures=$((failures + 1)); printf 'AU33 case %s: refused, it should have passed: %s\n' "$name" "$out" >&2; }
    else
      case "$out" in
        *"$want"*) ;;
        *) failures=$((failures + 1)); printf 'AU33 case %s: expected a breach starting with %s, got: %s\n' "$name" "$want" "${out:-nothing}" >&2 ;;
      esac
    fi
  }

  case_of unbroken "" ':'
  case_of keycloak-in-the-gate "AU32: src/auth/AuthGate.tsx" 'echo "const realm = \"keycloak\";" >> src/auth/AuthGate.tsx'
  case_of realm-path-in-the-client "AU32: src/api.ts" 'echo "const r = \"/realms/app\";" >> src/api.ts'
  case_of impl-read-twice "AU32: VITE_AUTH_IMPL" 'echo "export const x = import.meta.env.VITE_AUTH_IMPL;" > src/other.ts'
  case_of impl-loaded-elsewhere "AU32: src/other.ts loads an implementation" 'echo "export const x = () => import(\"./none\");" > src/other.ts'
  case_of dockerfile-without-argument "AU32: the Dockerfile" 'sed -i.bak "/^ARG AUTH_IMPL=/d" Dockerfile'
  case_of pkce-turned-off "AU33: a source of src/ names the setting that turns PKCE off" "echo \"export const s = { $pkce_off: true };\" > src/other.ts"
  case_of implicit-flow "AU33: a source of src/ asks for an implicit flow" 'echo "export const s = { response_type: \"id_token token\" };" > src/other.ts'
  case_of plain-challenge "AU33: a source of src/ asks for a plain challenge" 'echo "export const s = { code_challenge_method: \"plain\" };" > src/other.ts'
  case_of range-version "AU33: package.json must pin" 'sed -i.bak "s/\"oidc-client-ts\": \"/\"oidc-client-ts\": \"^/" package.json'
  case_of no-csp "AU34: nginx.conf sets no" 'sed -i.bak "/Content-Security-Policy/d" nginx.conf'
  case_of csp-unsafe-inline "AU34: the Content-Security-Policy allows" "sed -i.bak \"s/default-src 'self'/default-src 'self' 'unsafe-inline'/\" nginx.conf"
  case_of csp-wildcard "AU34: the Content-Security-Policy opens" "sed -i.bak \"s/default-src 'self'/default-src 'self' */\" nginx.conf"
  case_of csp-other-host "AU34: the Content-Security-Policy opens" "sed -i.bak \"s#default-src 'self'#default-src 'self' https://cdn.example.org#\" nginx.conf"

  if [ "$failures" -gt 0 ]; then
    printf '%s of %s AU33 case(s) failed.\n' "$failures" "$cases" >&2
    exit 1
  fi
  printf 'AU32, AU33 and AU34 hold on the front, and %s case(s) of breach are refused.\n' "$cases"
fi
