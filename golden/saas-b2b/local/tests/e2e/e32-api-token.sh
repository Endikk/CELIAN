#!/usr/bin/env bash
# control: AU40
# carries: FR-009, FR-012; ADR-019, conditions 1, 3, 4, 5, 7 and 8; AU40 to AU43
#
# The API and the sign-in against the real identity provider (spec 001, T174), after
# task up. The lite profile has no provider: the notes answer without a token and the
# API wrote its warning at start (AU43). In the standard profile:
# - a call to the notes without a token answers 401, and the two health routes answer
#   without one (AU43, condition 5);
# - a token that the realm gave to the test user, through a test client with the
#   audience mapper, is accepted (AU40, condition 4); the same token with its signature
#   altered is refused, and so is a token that a client without the audience mapper
#   was given (AU40);
# - the realm refuses an authorization request with no code challenge and with the
#   plain method, and shows its login page for S256 (AU42, condition 1);
# - from a pod that carries the label of the API, the keys of the realm answer by the
#   internal address of app-config, and the issuer that the discovery document announces
#   there is the AUTH_ISSUER of app-config (AU41, the point that ADR-013 left open).
# The test client and the test user are created here and removed when the test ends
# (lib/token.sh). Run by the CI on kind, never on a developer machine.
# shellcheck disable=SC2034 # E2E_CLIENT_LABELS and E2E_REQUEST_* are read by lib/e2e.sh
set -uo pipefail
# shellcheck disable=SC1091 # lib/e2e.sh is checked on its own
. "$(dirname -- "${BASH_SOURCE[0]}")/lib/e2e.sh"
# shellcheck disable=SC1091 # lib/token.sh is checked on its own
. "$(dirname -- "${BASH_SOURCE[0]}")/lib/token.sh"

readonly NO_AUDIENCE_CLIENT="e2e-noaud-client"
readonly FRONT_CLIENT="saas-b2b-front"
readonly AUTH_PATH="/realms/app/protocol/openid-connect/auth"
readonly CHALLENGE="E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"

must_succeed up || e2e_finish
adopt_profile

# api_status METHOD PATH [TOKEN]: the HTTP status of a call to the API through the gateway,
# with TOKEN as bearer when given, and none otherwise (E2E_ACCESS_TOKEN is not used here).
api_status() {
  local saved_token="$E2E_ACCESS_TOKEN" saved_headers="${E2E_REQUEST_HEADERS:-}"
  E2E_ACCESS_TOKEN=""
  E2E_REQUEST_HEADERS=""
  [ -z "${3:-}" ] || E2E_REQUEST_HEADERS="Authorization: Bearer $3"$'\r\n'
  http_request "$1" "$2" || HTTP_STATUS=""
  E2E_ACCESS_TOKEN="$saved_token"
  E2E_REQUEST_HEADERS="$saved_headers"
}

if [ "$E2E_PROFILE" = lite ]; then
  api_status GET /api/notes
  [ "$HTTP_STATUS" = 200 ] || fail "lite: GET /api/notes without a token answers \"$HTTP_STATUS\", 200 expected (AUTH_MODE Disabled)"
  logs="$(kube_e2e -n "$E2E_APP_NAMESPACE" logs deployment/api 2>&1)"
  case "$logs" in
    *"AUTH_MODE is Disabled"*) ;;
    *) fail "lite: the log of the API holds no warning \"AUTH_MODE is Disabled\" at start" ;;
  esac
  e2e_finish
  exit 0
fi

# --- standard profile -----------------------------------------------------------------

api_status GET /api/notes
[ "$HTTP_STATUS" = 401 ] || fail "standard: GET /api/notes without a token answers \"$HTTP_STATUS\", 401 expected (AU43)"
api_status POST /api/notes
[ "$HTTP_STATUS" = 401 ] || [ "$HTTP_STATUS" = 415 ] || fail "standard: POST /api/notes without a token answers \"$HTTP_STATUS\", 401 expected (AU43)"
for route in /api/healthz /api/readyz; do
  api_status GET "$route"
  [ "$HTTP_STATUS" = 200 ] || fail "standard: GET $route without a token answers \"$HTTP_STATUS\", 200 expected (condition 5)"
done
api_status GET /api/notes "not.a.token"
[ "$HTTP_STATUS" = 401 ] || fail "standard: a garbage token answers \"$HTTP_STATUS\", 401 expected"

# AU40: a token of the realm, then the same token altered, then a token without the audience.
e2e_sign_in || e2e_finish
good="$E2E_ACCESS_TOKEN"
api_status GET /api/notes "$good"
[ "$HTTP_STATUS" = 200 ] || fail "standard: a token of the realm app is answered \"$HTTP_STATUS\", 200 expected (AU40)"

# The signature is the third part; its first character is replaced by another one.
head_and_payload="${good%.*}"
signature="${good##*.}"
first="${signature:0:1}"
if [ "$first" = "A" ]; then swapped="B"; else swapped="A"; fi
altered="$head_and_payload.$swapped${signature:1}"
api_status GET /api/notes "$altered"
[ "$HTTP_STATUS" = 401 ] || fail "standard: a token with an altered signature is answered \"$HTTP_STATUS\", 401 expected (AU40)"

if e2e_make_client "$NO_AUDIENCE_CLIENT" no && e2e_password_token "$NO_AUDIENCE_CLIENT"; then
  api_status GET /api/notes "$E2E_LAST_TOKEN"
  [ "$HTTP_STATUS" = 401 ] || fail "standard: a token without the audience of the API is answered \"$HTTP_STATUS\", 401 expected (AU40)"
else
  fail "standard: no token could be had from a client without the audience mapper (HTTP ${HTTP_STATUS:-none})"
fi
e2e_remove_by clients "clientId=$NO_AUDIENCE_CLIENT"

# AU42: the authorization endpoint of the realm.
redirect="http%3A%2F%2Flocalhost%3A$E2E_GATEWAY_HTTP_PORT%2F"
base="$AUTH_PATH?client_id=$FRONT_CLIENT&response_type=code&scope=openid&redirect_uri=$redirect&state=e2e&nonce=e2e"
refused() {
  e2e_gateway_call GET "$1" || { fail "no answer from the authorization endpoint ($2)"; return 0; }
  case "$HTTP_STATUS" in
    302 | 303) case "$HTTP_HEADERS" in *error=*) return 0 ;; esac ;;
    400) return 0 ;;
  esac
  fail "the realm answered \"$HTTP_STATUS\" to an authorization request $2: it must refuse it (AU42, condition 1)"
}
refused "$base" "without a code challenge"
refused "$base&code_challenge=$CHALLENGE&code_challenge_method=plain" "with the plain method"
if e2e_gateway_call GET "$base&code_challenge=$CHALLENGE&code_challenge_method=S256"; then
  [ "$HTTP_STATUS" = 200 ] || fail "the realm answered \"$HTTP_STATUS\" to a request with a S256 challenge, 200 (its login page) expected: the refusals above prove nothing otherwise"
else
  fail "no answer from the authorization endpoint (S256 control)"
fi

# AU41: the keys and the issuer by the internal address, from a pod with the label of the API.
config_issuer="$(kube_e2e -n "$E2E_APP_NAMESPACE" get configmap app-config --output 'jsonpath={.data.AUTH_ISSUER}' 2>/dev/null)"
keys_uri="$(kube_e2e -n "$E2E_APP_NAMESPACE" get configmap app-config --output 'jsonpath={.data.AUTH_KEYS_URI}' 2>/dev/null)"
keys_host="${keys_uri#http://}"
keys_host="${keys_host%%/*}"
keys_path="/${keys_uri#http://*/}"
# shellcheck disable=SC2016 # expanded by bash in the pod
fetch='exec 3<>"/dev/tcp/$0/$1" || exit 3
printf "GET %s HTTP/1.1\r\nHost: %s:%s\r\nConnection: close\r\n\r\n" "$2" "$0" "$1" >&3
cat <&3'
# shellcheck disable=SC2016 # expanded by bash in the pod
script="FETCH='$fetch'; timeout 30 bash -c \"\$FETCH\" ${keys_host%%:*} ${keys_host##*:} $keys_path; echo \"exit \$?\"; timeout 30 bash -c \"\$FETCH\" ${keys_host%%:*} ${keys_host##*:} /realms/app/.well-known/openid-configuration; echo \"exit \$?\""
E2E_CLIENT_LABELS="app.kubernetes.io/name=api"
client_pod "$E2E_APP_NAMESPACE" e32-internal "$script"
if [ "$STATUS" -ne 0 ]; then
  fail "the client pod of AU41 did not run to its end"
  show_output
else
  case "$OUTPUT" in
    *'"keys"'*) printf 'note: the keys answer at the internal address %s of app-config.\n' "$keys_uri" ;;
    *) fail "AU41: AUTH_KEYS_URI $keys_uri gives no key set from a pod labelled app.kubernetes.io/name=api" ;;
  esac
  announced="$(printf '%s' "$OUTPUT" | sed -n 's/.*"issuer":"\([^"]*\)".*/\1/p' | head -n 1)"
  printf 'note: by the internal address, the discovery document announces the issuer %s; app-config says %s.\n' "$announced" "$config_issuer"
  [ "$announced" = "$config_issuer" ] || fail "AU41: the issuer announced by the internal address is \"$announced\", AUTH_ISSUER of app-config is \"$config_issuer\": the API would refuse every token"
fi

e2e_finish
