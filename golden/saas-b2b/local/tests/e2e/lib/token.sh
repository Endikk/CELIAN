#!/usr/bin/env bash
# Access tokens of the realm app for the tests on kind (ADR-019, T174). Sourced after
# lib/e2e.sh by the tests that call the notes of a standard profile, where the API
# answers 401 to a call without a valid token. The lite profile checks no token: every
# function here does nothing there.
#
# A test creates its own client and its own user in the realm, through the
# administration API of Keycloak on the gateway, with the bootstrap administrator of the
# Secret idp-admin, and removes both when it ends. The password of the test user is
# drawn here, kept in memory and put in requests by builtins of bash only (printf, and
# the shell itself): no process holds it and no argument carries it. The client has the
# audience mapper of the API; its direct access grant is for the tests alone, and
# deleted with it (the delivered realm holds no client of tests, S33).
#
# No function is run in the local session of a developer: the tests run on kind, in the
# CI (the cluster of a machine is its owner's).

# shellcheck disable=SC2034 # E2E_ACCESS_TOKEN, E2E_TOKEN_STAMP and E2E_REQUEST_CONTENT_TYPE are read by http_request in lib/e2e.sh
readonly E2E_TOKEN_REALM="app"
readonly E2E_TOKEN_CLIENT="e2e-token-client"
readonly E2E_TOKEN_USER="e2e-token-user"
E2E_ACCESS_TOKEN=""
E2E_TOKEN_STAMP=0
E2E_TEST_PASSWORD=""
E2E_ADMIN_TOKEN=""

# e2e_gateway_call METHOD PATH [BODY] [HEADERS]: http_request with the Host header that
# Keycloak builds its addresses from (host and port of the gateway), form encoding when
# E2E_REQUEST_CONTENT_TYPE says so; restores the settings it changed.
e2e_gateway_call() {
  local saved_host="${E2E_REQUEST_HOST:-}" saved_headers="${E2E_REQUEST_HEADERS:-}" rc=0
  E2E_REQUEST_HOST="$E2E_HOST:$E2E_GATEWAY_HTTP_PORT"
  E2E_REQUEST_HEADERS="${4:-}"
  http_request "$1" "$2" "${3:-}" || rc=$?
  E2E_REQUEST_HOST="$saved_host"
  E2E_REQUEST_HEADERS="$saved_headers"
  E2E_REQUEST_CONTENT_TYPE=""
  return "$rc"
}

# e2e_admin_token: the access token of the bootstrap administrator, in E2E_ADMIN_TOKEN
# (it lives 60 seconds, so each use asks for a new one).
e2e_admin_token() {
  local user password
  E2E_ADMIN_TOKEN=""
  user="$(secret_value "$E2E_IDP_ADMIN_SECRET" username 2>/dev/null)"
  password="$(secret_value "$E2E_IDP_ADMIN_SECRET" password 2>/dev/null)"
  [ -n "$user" ] && [ -n "$password" ] || return 1
  E2E_REQUEST_CONTENT_TYPE="application/x-www-form-urlencoded"
  e2e_gateway_call POST /realms/master/protocol/openid-connect/token \
    "grant_type=password&client_id=admin-cli&username=$user&password=$password" || { password=""; return 1; }
  password=""
  [ "$HTTP_STATUS" = 200 ] || return 1
  E2E_ADMIN_TOKEN="$(json_field access_token)"
  [ -n "$E2E_ADMIN_TOKEN" ]
}

# e2e_admin METHOD PATH [BODY]: a call to the administration API of the realm app, with a
# new administrator token. Sets HTTP_STATUS and HTTP_BODY.
e2e_admin() {
  e2e_admin_token || return 1
  e2e_gateway_call "$1" "/admin/realms/$E2E_TOKEN_REALM$2" "${3:-}" "Authorization: Bearer $E2E_ADMIN_TOKEN"$'\r\n'
}

# e2e_first_id: the id of the first object of the list in HTTP_BODY. json_field takes the
# last match, which in a client with protocol mappers is the id of a mapper: the client
# was never removed and its next creation answered 409.
e2e_first_id() {
  printf '%s' "$HTTP_BODY" | grep -o '"id":"[^"]*"' | head -n 1 | cut -d '"' -f 4
}

# e2e_error_of_body: the error and its description in the answer of a refused token request
# (a refusal carries no token, so nothing secret is printed).
e2e_error_of_body() {
  printf "%s: %s" "$(json_field error)" "$(json_field error_description)"
}

# e2e_remove_by KIND QUERY: removes the object of KIND (clients or users) that QUERY finds.
e2e_remove_by() {
  local id
  e2e_admin GET "/$1?$2&exact=true" || return 0
  [ "$HTTP_STATUS" = 200 ] || return 0
  id="$(e2e_first_id)"
  [ -z "$id" ] || e2e_admin DELETE "/$1/$id" || :
}

# e2e_remove_test_objects: the test client and the test user, when they exist.
e2e_remove_test_objects() {
  e2e_remove_by clients "clientId=$E2E_TOKEN_CLIENT"
  e2e_remove_by users "username=$E2E_TOKEN_USER"
}

# e2e_make_client CLIENT_ID WITH_AUDIENCE: a public client with the direct access grant,
# the audience mapper of the API only when WITH_AUDIENCE is yes. True on 201.
e2e_make_client() {
  local mapper=""
  if [ "$2" = yes ]; then
    mapper=',"protocolMappers":[{"name":"audience-of-the-api","protocol":"openid-connect","protocolMapper":"oidc-audience-mapper","config":{"included.client.audience":"saas-b2b-api","access.token.claim":"true","id.token.claim":"false"}}]'
  fi
  e2e_admin POST /clients '{"clientId":"'"$1"'","enabled":true,"publicClient":true,"standardFlowEnabled":false,"directAccessGrantsEnabled":true'"$mapper"'}' || return 1
  [ "$HTTP_STATUS" = 201 ]
}

# e2e_password_token CLIENT_ID: asks for the access token of the test user for CLIENT_ID and
# sets E2E_LAST_TOKEN, empty on failure.
e2e_password_token() {
  E2E_LAST_TOKEN=""
  E2E_REQUEST_CONTENT_TYPE="application/x-www-form-urlencoded"
  e2e_gateway_call POST "/realms/$E2E_TOKEN_REALM/protocol/openid-connect/token" \
    "grant_type=password&client_id=$1&username=$E2E_TOKEN_USER&password=$E2E_TEST_PASSWORD&scope=openid" || return 1
  [ "$HTTP_STATUS" = 200 ] || return 1
  E2E_LAST_TOKEN="$(json_field access_token)"
  [ -n "$E2E_LAST_TOKEN" ]
}

# e2e_clean_on_exit: adds the removal of the test client and user to the EXIT trap, once,
# after what the test already trapped (E07 puts its sources back). A test that fails before
# it has a token, or that stops early, leaves nothing for the next one.
E2E_EXIT_TRAP_SET=""
e2e_clean_on_exit() {
  local current words
  [ -z "$E2E_EXIT_TRAP_SET" ] || return 0
  E2E_EXIT_TRAP_SET=yes
  current="$(trap -p EXIT)"
  if [ -n "$current" ]; then
    # "trap -- 'command' EXIT", quoted by bash itself: the command is the third word.
    eval "words=($current)"
    current="${words[2]}; "
  fi
  # shellcheck disable=SC2064 # the earlier trap is put in the text on purpose
  trap "${current}e2e_remove_test_objects" EXIT
}

# e2e_sign_in: standard profile only. Removes what an earlier run left, creates the test
# client and user, and gets a token: from then on, http_request carries it on /api.
e2e_sign_in() {
  [ "${E2E_PROFILE:-}" = standard ] || return 0
  e2e_clean_on_exit
  e2e_remove_test_objects
  E2E_TEST_PASSWORD="$(openssl rand -hex 24)"
  e2e_make_client "$E2E_TOKEN_CLIENT" yes || { fail "the test client $E2E_TOKEN_CLIENT was not created (HTTP ${HTTP_STATUS:-none})"; return 1; }
  # Keycloak 26.8 answers "Account is not fully set up" (invalid_grant, HTTP 400) to a user
  # without email, first name and last name: the profile of the realm asks for them.
  e2e_admin POST /users '{"username":"'"$E2E_TOKEN_USER"'","email":"e2e-token-user@example.test","emailVerified":true,"firstName":"E2E","lastName":"Token","enabled":true,"credentials":[{"type":"password","value":"'"$E2E_TEST_PASSWORD"'","temporary":false}]}' || :
  [ "$HTTP_STATUS" = 201 ] || { fail "the test user $E2E_TOKEN_USER was not created (HTTP ${HTTP_STATUS:-none})"; return 1; }
  e2e_renew_token
}

# e2e_renew_token: a new access token of the test user, kept in E2E_ACCESS_TOKEN.
e2e_renew_token() {
  e2e_password_token "$E2E_TOKEN_CLIENT" || { fail "no access token for the test user (HTTP ${HTTP_STATUS:-none}): $(e2e_error_of_body)"; return 1; }
  E2E_ACCESS_TOKEN="$E2E_LAST_TOKEN"
  E2E_TOKEN_STAMP="$(date +%s)"
}

# e2e_sign_out: forgets the token and removes the test client and user.
e2e_sign_out() {
  E2E_ACCESS_TOKEN=""
  E2E_LAST_TOKEN=""
  [ "${E2E_PROFILE:-}" = standard ] || return 0
  e2e_remove_test_objects
  E2E_TEST_PASSWORD=""
}
