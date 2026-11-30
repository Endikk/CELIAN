#!/usr/bin/env bash
# control: E29
# carries: FR-004, FR-006; ADR-007, condition 1; ADR-013, conditions 3 to 9 and 11
#
# The identity layer, Keycloak, as it runs after task up (spec 001, step 15).
# The lite profile carries none: no StatefulSet keycloak, no Secret idp-admin
# nor idp-db. In the standard profile:
# - the pod keycloak-0 is Ready, has not restarted (an out-of-memory kill under
#   its limit would show here), runs with a memory request and a limit, and the
#   setup Job of task up is gone (conditions 3 and 11);
# - the discovery document of the realm app, asked through the gateway, names
#   the issuer http://localhost:PORT/realms/app, and a forged X-Forwarded-Host,
#   X-Forwarded-Proto and Forwarded change neither the issuer nor anything
#   else (condition 4);
# - through the gateway /metrics and /health answer nothing of Keycloak, and
#   the console of administration answers under /admin/ (conditions 5 and the
#   answer of Lucas to question 2);
# - the password of the bootstrap administrator opens a session on the realm
#   master, with the issuer that the hostname fixes; every known value of
#   ADR-007 and of ADR-013, condition 6, and the empty value, is refused with
#   invalid_grant, under the threshold of brute-force detection, and the value
#   of the Secret is accepted after them (the control of M8 of BENCH-012);
#   the values go from the memory of this test to the socket through printf, a
#   builtin of bash, and are never printed;
# - brute-force detection is on in the realms master and app, the client of the
#   front is public with PKCE and no password flow, the realm holds no secret
#   (condition 7 and 8);
# - the NetworkPolicy of Keycloak: a pod without the label of the API gets no
#   answer on 8080, a pod with it gets the discovery document, and even it
#   reaches nothing on 9000 (conditions 3 and 4); the internal address
#   announces the issuer of the gateway and its own address for the keys, the
#   fact that ADR-013 left to try.
# shellcheck disable=SC2034 # E2E_CLIENT_LABELS and E2E_REQUEST_* are read by lib/e2e.sh
set -uo pipefail
# shellcheck disable=SC1091 # lib/e2e.sh is checked on its own
. "$(dirname -- "${BASH_SOURCE[0]}")/lib/e2e.sh"

readonly REALM_APP="app"
readonly FRONT_CLIENT="saas-b2b-front"
readonly ISSUER_PREFIX="http://$E2E_HOST:$E2E_GATEWAY_HTTP_PORT/realms"
readonly TOKEN_PATH="/realms/master/protocol/openid-connect/token"
# Brute-force detection counts a failure per user, and locks the user for
# a minute when two failures come within one second (quick login check):
# the attempts of the control of M8 are two seconds apart, and there are fewer
# of them than the threshold of 30 failures that the layer keeps.
readonly ATTEMPT_PAUSE_SECONDS=2
readonly DISCOVERY_PATH="/realms/$REALM_APP/.well-known/openid-configuration"

must_succeed up || e2e_finish
adopt_profile

if [ "$E2E_PROFILE" = lite ]; then
  if kube_e2e -n "$E2E_APP_NAMESPACE" get statefulset keycloak >/dev/null 2>&1; then
    fail "the lite profile runs a StatefulSet keycloak: it carries no identity provider (ADR-013, question 1)"
  fi
  for secret in $E2E_IDP_SECRETS; do
    if kube_e2e -n "$E2E_APP_NAMESPACE" get secret "$secret" >/dev/null 2>&1; then
      fail "the lite profile holds the Secret $secret of the identity layer"
    fi
  done
  e2e_finish
fi

# The pod.
pod="keycloak-0"
ready="$(kube_e2e -n "$E2E_APP_NAMESPACE" get pod "$pod" --output 'jsonpath={.status.conditions[?(@.type=="Ready")].status}' 2>/dev/null)"
[ "$ready" = True ] || fail "the pod $pod is not Ready (Ready=\"$ready\")"
restarts="$(kube_e2e -n "$E2E_APP_NAMESPACE" get pod "$pod" --output 'jsonpath={.status.containerStatuses[*].restartCount}' 2>/dev/null)"
[ "$restarts" = 0 ] || fail "the pod $pod restarted (restartCount=\"$restarts\"): an out-of-memory kill under its limit, or a failing probe (condition 11)"
limits="$(kube_e2e -n "$E2E_APP_NAMESPACE" get pod "$pod" --output 'jsonpath={.spec.containers[0].resources.requests.memory}/{.spec.containers[0].resources.limits.memory}' 2>/dev/null)"
case "$limits" in
  ?*/?*) printf 'note: Keycloak requests %s of memory, limit %s.\n' "${limits%%/*}" "${limits##*/}" ;;
  *) fail "the container of $pod has no memory request or no memory limit (\"$limits\"; condition 11)" ;;
esac
if kube_e2e -n "$E2E_APP_NAMESPACE" get job idp-setup >/dev/null 2>&1; then
  fail "the setup Job idp-setup is still there after task up: it is removed once it answers"
fi

# The discovery document through the gateway, and the forged headers.
if ! http_request GET "$DISCOVERY_PATH" || [ "$HTTP_STATUS" != 200 ]; then
  fail "GET $DISCOVERY_PATH through the gateway answered \"${HTTP_STATUS:-nothing}\", 200 expected"
else
  issuer="$(json_field issuer)"
  [ "$issuer" = "$ISSUER_PREFIX/$REALM_APP" ] || fail "the issuer of the realm $REALM_APP is \"$issuer\", \"$ISSUER_PREFIX/$REALM_APP\" expected (condition 4)"
  jwks="$(json_field jwks_uri)"
  case "$jwks" in
    "$ISSUER_PREFIX/$REALM_APP/"*) ;;
    *) fail "the jwks_uri through the gateway is \"$jwks\", under \"$ISSUER_PREFIX/$REALM_APP/\" expected" ;;
  esac
fi
E2E_REQUEST_HEADERS=$'X-Forwarded-Host: evil.example\r\nX-Forwarded-Proto: https\r\nX-Forwarded-Port: 443\r\nForwarded: host=evil.example;proto=https\r\n'
if http_request GET "$DISCOVERY_PATH" && [ "$HTTP_STATUS" = 200 ]; then
  [ "$(json_field issuer)" = "$ISSUER_PREFIX/$REALM_APP" ] || fail "forged X-Forwarded-Host and Forwarded headers changed the issuer to \"$(json_field issuer)\" (condition 4)"
  case "$HTTP_BODY" in
    *evil.example*) fail "forged forwarding headers reached the discovery document of Keycloak (condition 4)" ;;
  esac
else
  fail "the discovery document answered \"${HTTP_STATUS:-nothing}\" to a request with forged forwarding headers"
fi
E2E_REQUEST_HEADERS=""

# Paths that Keycloak must not give through the gateway (condition 5).
for path in /metrics /health /health/ready /health/live; do
  if http_request GET "$path"; then
    case "$HTTP_BODY" in
      *'"status"'* | *'# HELP'* | *jvm_* | *vendor_*) fail "$path through the gateway answers with the health or the metrics of Keycloak (condition 5)" ;;
    esac
    [ "$HTTP_STATUS" != 200 ] || fail "$path through the gateway answers 200: it must be the 404 of the front, not a page of Keycloak (condition 5)"
  else
    fail "GET $path through the gateway gave no answer"
  fi
done
if http_request GET /admin/master/console/; then
  case "$HTTP_STATUS" in
    200 | 302) printf 'note: the console of administration answers %s under /admin/ through the gateway (question 2 of ADR-013).\n' "$HTTP_STATUS" ;;
    *) fail "the console of administration answers \"$HTTP_STATUS\" under /admin/ through the gateway, 200 or 302 expected (question 2 of ADR-013)" ;;
  esac
else
  fail "GET /admin/master/console/ through the gateway gave no answer"
fi

# jwt_claim TOKEN NAME: a string claim of the payload of a JWT, empty when
# absent. The payload is base64url; the padding is put back.
jwt_claim() {
  local payload pad
  payload="${1#*.}"
  payload="${payload%%.*}"
  payload="$(printf '%s' "$payload" | tr '_-' '/+')"
  pad=$(((4 - ${#payload} % 4) % 4))
  while [ "$pad" -gt 0 ]; do
    payload="$payload="
    pad=$((pad - 1))
  done
  printf '%s' "$payload" | openssl base64 -d -A 2>/dev/null | sed -n 's/.*"'"$2"'":"\([^"]*\)".*/\1/p'
}

# password_grant USER PASSWORD: the password grant of the client admin-cli on
# the realm master, through the gateway. Sets HTTP_STATUS and HTTP_BODY. The
# request goes through printf, a builtin of bash: no process holds the value.
password_grant() {
  E2E_REQUEST_CONTENT_TYPE="application/x-www-form-urlencoded"
  http_request POST "$TOKEN_PATH" "grant_type=password&client_id=admin-cli&username=$1&password=$2"
  E2E_REQUEST_CONTENT_TYPE=""
}

admin_user="$(secret_value "$E2E_IDP_ADMIN_SECRET" username 2>/dev/null)"
admin_password="$(secret_value "$E2E_IDP_ADMIN_SECRET" password 2>/dev/null)"
if [ -z "$admin_user" ] || [ -z "$admin_password" ]; then
  fail "the Secret $E2E_IDP_ADMIN_SECRET has no readable username and password"
  e2e_finish
fi

# The control of M8: each known value is refused, the value of the Secret is
# accepted after them.
attempts=0
for known in $E2E_KNOWN_VALUES ""; do
  if [ "$known" = "$admin_password" ]; then
    fail "the password of $E2E_IDP_ADMIN_SECRET is a known value"
    continue
  fi
  password_grant "$admin_user" "$known"
  attempts=$((attempts + 1))
  if [ "$HTTP_STATUS" != 401 ] || [ "$(json_field error)" != invalid_grant ]; then
    fail "a known value was answered \"$HTTP_STATUS\" ($(json_field error)), 401 invalid_grant expected: Keycloak accepts it or locks the account (attempt $attempts)"
  fi
  sleep "$ATTEMPT_PAUSE_SECONDS"
done
password_grant "$admin_user" "$admin_password"
token=""
if [ "$HTTP_STATUS" = 200 ]; then
  token="$(json_field access_token)"
  [ -n "$token" ] || fail "the session of the bootstrap administrator has no access_token"
else
  fail "the password of $E2E_IDP_ADMIN_SECRET was answered \"$HTTP_STATUS\" ($(json_field error)) after $attempts refused values, 200 expected"
fi
printf 'note: %s known values refused with invalid_grant, then the value of %s accepted.\n' "$attempts" "$E2E_IDP_ADMIN_SECRET"
if [ -n "$token" ]; then
  [ "$(jwt_claim "$token" iss)" = "$ISSUER_PREFIX/master" ] || fail "the issuer of the token on master is \"$(jwt_claim "$token" iss)\", \"$ISSUER_PREFIX/master\" expected (condition 4)"
fi
admin_password=""

# The realms and the client of the front, read by the administration API with
# the token, which stays in the memory of this test.
if [ -n "$token" ]; then
  E2E_REQUEST_HEADERS="Authorization: Bearer $token"$'\r\n'
  for realm in master "$REALM_APP"; do
    if http_request GET "/admin/realms/$realm" && [ "$HTTP_STATUS" = 200 ]; then
      case "$HTTP_BODY" in
        *'"bruteForceProtected":true'*) ;;
        *) fail "brute-force detection is not on in the realm $realm (condition 7)" ;;
      esac
    else
      fail "GET /admin/realms/$realm answered \"${HTTP_STATUS:-nothing}\", 200 expected"
    fi
  done
  if http_request GET "/admin/realms/$REALM_APP" && [ "$HTTP_STATUS" = 200 ]; then
    case "$HTTP_BODY" in
      *'"registrationAllowed":true'*) ;;
      *) fail "registration is not open in the realm $REALM_APP (question 5 of ADR-013)" ;;
    esac
  fi
  if http_request GET "/admin/realms/$REALM_APP/clients?clientId=$FRONT_CLIENT" && [ "$HTTP_STATUS" = 200 ]; then
    for want in '"publicClient":true' '"directAccessGrantsEnabled":false' '"implicitFlowEnabled":false' '"serviceAccountsEnabled":false' '"pkce.code.challenge.method":"S256"'; do
      case "$HTTP_BODY" in
        *"$want"*) ;;
        *) fail "the client $FRONT_CLIENT does not have $want (condition 8)" ;;
      esac
    done
    case "$HTTP_BODY" in
      *'"secret"'* | *'*"'*) fail "the client $FRONT_CLIENT holds a secret or a wildcard (condition 8)" ;;
    esac
  else
    fail "GET the client $FRONT_CLIENT answered \"${HTTP_STATUS:-nothing}\", 200 expected"
  fi
  if http_request GET "/admin/realms/$REALM_APP/users/count" && [ "$HTTP_STATUS" = 200 ]; then
    [ "$HTTP_BODY" = 0 ] || fail "the realm $REALM_APP holds $HTTP_BODY user(s) after task up: no user is created in advance (question 5 of ADR-013)"
  fi
  # A call that changes something, with the Origin that the console of
  # administration sends from the address of the gateway: behind a proxy, and
  # without proxy-headers, Keycloak may refuse such a call with a 403 (page of
  # Keycloak on reverse proxies, read on 2026-11-30). The user it makes is removed.
  E2E_REQUEST_HEADERS="Authorization: Bearer $token"$'\r\n'"Origin: http://$E2E_HOST:$E2E_GATEWAY_HTTP_PORT"$'\r\n'
  if http_request POST "/admin/realms/$REALM_APP/users" '{"username":"e29-origin","enabled":true}' && [ "$HTTP_STATUS" = 201 ]; then
    http_request GET "/admin/realms/$REALM_APP/users?username=e29-origin"
    created="$(json_field id)"
    [ -z "$created" ] || http_request DELETE "/admin/realms/$REALM_APP/users/$created"
    [ "$HTTP_STATUS" = 204 ] || fail "the user e29-origin made by the test was not removed (DELETE answered \"$HTTP_STATUS\")"
  else
    fail "an administration call with the Origin of the gateway answered \"${HTTP_STATUS:-nothing}\", 201 expected (condition 4: proxy headers, hostname)"
  fi
  E2E_REQUEST_HEADERS=""
fi
token=""

# The NetworkPolicy of Keycloak and the internal address. The scripts hold no
# secret: they are arguments of the pod.
# shellcheck disable=SC2016 # expanded by bash in the pod
fetch='exec 3<>"/dev/tcp/$0/$1" || exit 3
printf "GET %s HTTP/1.1\r\nHost: keycloak:8080\r\nConnection: close\r\n\r\n" "$2" >&3
cat <&3'
service="keycloak.$E2E_APP_NAMESPACE.svc.cluster.local"
pod_ip="$(kube_e2e -n "$E2E_APP_NAMESPACE" get pod "$pod" --output 'jsonpath={.status.podIP}' 2>/dev/null)"
# shellcheck disable=SC2016 # expanded by bash in the pod
admitted_script="FETCH='$fetch'; timeout 30 bash -c \"\$FETCH\" $service 8080 $DISCOVERY_PATH; echo \"exit \$?\"; timeout 5 bash -c 'exec 3<>/dev/tcp/\$0/9000' $pod_ip; echo \"management: exit \$?\""
# shellcheck disable=SC2016 # expanded by bash in the pod
blocked_script="timeout 5 bash -c 'exec 3<>/dev/tcp/\$0/8080' $service; echo \"exit \$?\""

E2E_CLIENT_LABELS="app.kubernetes.io/name=api"
client_pod "$E2E_APP_NAMESPACE" e29-admitted "$admitted_script"
if [ "$STATUS" -ne 0 ]; then
  fail "the admitted client pod did not run to its end"
  show_output
else
  case "$OUTPUT" in
    *'HTTP/1.1 200'*) ;;
    *) fail "a pod labelled app.kubernetes.io/name=api got no 200 from Keycloak on 8080: the NetworkPolicy shuts the API out" ;;
  esac
  case "$OUTPUT" in
    *"\"issuer\":\"$ISSUER_PREFIX/$REALM_APP\""*) printf 'note: by the internal address, the discovery document announces the issuer of the gateway %s.\n' "$ISSUER_PREFIX/$REALM_APP" ;;
    *) fail "by the internal address, the discovery document does not announce the issuer \"$ISSUER_PREFIX/$REALM_APP\" (condition 4)" ;;
  esac
  internal_keys="$(printf '%s' "$OUTPUT" | sed -n 's/.*"jwks_uri":"\([^"]*\)".*/\1/p')"
  printf 'note: by the internal address, jwks_uri is %s.\n' "$internal_keys"
  case "$OUTPUT" in
    *"management: exit 0"*) fail "a pod labelled app.kubernetes.io/name=api reaches port 9000 of Keycloak, the health and the metrics (condition 3)" ;;
    *"management: exit "*) ;;
    *) fail "the management port test of the admitted pod printed no result" ;;
  esac
fi
E2E_CLIENT_LABELS="app.kubernetes.io/name=other"
client_pod "$E2E_APP_NAMESPACE" e29-unlabelled "$blocked_script"
if [ "$STATUS" -ne 0 ]; then
  fail "the unlabelled client pod did not run to its end"
  show_output
else
  case "$OUTPUT" in
    *"exit 0"*) fail "a pod of $E2E_APP_NAMESPACE with another label reaches port 8080 of Keycloak: the NetworkPolicy does not hold (condition 4)" ;;
    *"exit 124"*) printf 'note: a pod with another label gets no answer on 8080, the NetworkPolicy of Keycloak holds.\n' ;;
    *) fail "the unlabelled client pod ended with \"$OUTPUT\", a timeout (exit 124) expected" ;;
  esac
fi
unset E2E_CLIENT_LABELS

e2e_finish
