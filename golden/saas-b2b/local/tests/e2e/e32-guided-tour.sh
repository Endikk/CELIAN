#!/usr/bin/env bash
# control: E32
# carries: FR-001, FR-004, FR-006; ADR-013; ADR-014; spec 001, T154 (guided tour)
#
# What the guided tour of the README (section "Visite guidée") asks of the
# environment that task up left (spec 001, step 17):
# - task access succeeds and prints the front, the API and its readiness; in
#   the standard profile it also prints Mailpit and the console of Keycloak
#   with the credentials of mail-ui-auth and idp-admin, which this test
#   compares, in memory, with the Secrets; in the lite profile it prints
#   nothing of Mailpit or Keycloak (S41 plays the failure cases);
# - standard only: the realm app points at the SMTP server of Mailpit (the
#   setup Job of task up sets it), and a mail that Keycloak sends really
#   arrives in Mailpit. The test makes a user of its own in the realm app,
#   asks the administration API for the action Verify Email (the mail that
#   the console sends from "Credential Reset"), reads the mail through the
#   gateway with the credential of mail-ui-auth, checks its sender and that
#   its link starts at the gateway, then removes the user (by its user name,
#   whatever happened) and its own mail (by its identifier: never the delete of
#   every mail, which would erase those of a person on the tour), and compares
#   the number of users before and after. No
#   pod, no docker exec: the same two doors as a person, the gateway.
# The credentials stay in the memory of this shell, go through pipes and
# bash builtins, and no message prints them; the output of task access, which
# holds them, is never shown by this test.
# shellcheck disable=SC2034 # E2E_REQUEST_* are read by lib/e2e.sh
set -uo pipefail

# shellcheck disable=SC1091 # lib/e2e.sh is checked on its own
. "$(dirname -- "${BASH_SOURCE[0]}")/lib/e2e.sh"

readonly REALM_APP="app"
readonly TOKEN_PATH="/realms/master/protocol/openid-connect/token"
readonly MAIL_MESSAGES="/mail/api/v1/messages"
readonly SENDER="keycloak@saas-b2b.invalid"
readonly MAIL_WAIT_SECONDS=60
readonly MAIL_PAUSE_SECONDS=2
readonly ADDRESS_BASE="http://$E2E_HOST:$E2E_GATEWAY_HTTP_PORT"

admin_user=""
admin_password=""
good_header=""
user_id=""
user_name=""
email=""

# admin_headers: a fresh session of the bootstrap administrator on the realm
# master (its tokens live 60 s), as E2E_REQUEST_HEADERS. Fails without one.
admin_headers() {
  E2E_REQUEST_HEADERS=""
  E2E_REQUEST_CONTENT_TYPE="application/x-www-form-urlencoded"
  http_request POST "$TOKEN_PATH" "grant_type=password&client_id=admin-cli&username=$admin_user&password=$admin_password" || HTTP_STATUS="none"
  E2E_REQUEST_CONTENT_TYPE=""
  local token=""
  [ "$HTTP_STATUS" = 200 ] && token="$(json_field access_token)"
  [ -n "$token" ] || return 1
  E2E_REQUEST_HEADERS="Authorization: Bearer $token"$'\r\n'
}

# mail_headers: the credential of the interface of Mailpit, as
# E2E_REQUEST_HEADERS.
mail_headers() {
  E2E_REQUEST_HEADERS="$good_header"$'\r\n'
}

# test_mail_id: the identifier, in Mailpit, of the one mail addressed to the test
# user (the search "to:" of Mailpit, https://mailpit.axllent.org/docs/usage/search-filters/,
# read on 2026-12-01); empty when there is none. It leaves every other mail
# alone: a person who follows the tour may have mails of their own there.
test_mail_id() {
  [ -n "$email" ] && [ -n "$good_header" ] || return 0
  mail_headers
  if http_request GET "/mail/api/v1/search?query=to:$email" && [ "$HTTP_STATUS" = 200 ]; then
    json_field ID
  fi
}

# The test user is removed by its user name, whether or not its identifier was
# read, and its mail by its identifier alone, never with the delete of every
# message of Mailpit.
cleanup() {
  if [ -n "$user_name" ] && admin_headers; then
    if [ -z "$user_id" ] && http_request GET "/admin/realms/$REALM_APP/users?username=$user_name&exact=true" && [ "$HTTP_STATUS" = 200 ]; then
      user_id="$(json_field id)"
    fi
    if [ -n "$user_id" ]; then
      http_request DELETE "/admin/realms/$REALM_APP/users/$user_id" >/dev/null 2>&1 || :
    fi
  fi
  local mail_id
  mail_id="$(test_mail_id)"
  if [ -n "$mail_id" ]; then
    mail_headers
    http_request DELETE "$MAIL_MESSAGES" "{\"IDs\":[\"$mail_id\"]}" >/dev/null 2>&1 || :
  fi
  E2E_REQUEST_HEADERS=""
  admin_password=""
}
trap cleanup EXIT

must_succeed up || e2e_finish
adopt_profile

# --- task access --------------------------------------------------------------

run_task access
if [ "$STATUS" -ne 0 ]; then
  fail "task access failed with exit status $STATUS: $OUTPUT"
  e2e_finish
fi
for line in "Front: $ADDRESS_BASE/" "API: $ADDRESS_BASE/api/" "API readiness: $ADDRESS_BASE/api/readyz"; do
  case "$OUTPUT" in
    *"$line"*) ;;
    *) fail "the output of task access lacks the line \"$line\"" ;;
  esac
done

if [ "$E2E_PROFILE" = lite ]; then
  for word in Mailpit Keycloak "password:" /mail/ /admin/ /realms/; do
    case "$OUTPUT" in
      *"$word"*) fail "task access prints \"$word\" in the lite profile, which has no Mailpit and no Keycloak" ;;
    esac
  done
  OUTPUT=""
  printf 'note: profile lite, no mail server and no identity provider: only the addresses were checked.\n'
  e2e_finish
  # e2e_finish returns when nothing failed: stop here, the checks below are the
  # standard profile's.
  exit 0
fi

for line in "Mailpit: $ADDRESS_BASE/mail/" "Keycloak console: $ADDRESS_BASE/admin/" "Account page of the realm app: $ADDRESS_BASE/realms/$REALM_APP/account"; do
  case "$OUTPUT" in
    *"$line"*) ;;
    *) fail "the output of task access lacks the line \"$line\"" ;;
  esac
done
if ! credential="$(mail_credential)" || [ -z "$credential" ]; then
  fail "the Secret $E2E_MAIL_SECRET has no readable key $E2E_MAIL_KEY"
  e2e_finish
fi
admin_user="$(secret_value "$E2E_IDP_ADMIN_SECRET" username 2>/dev/null)"
admin_password="$(secret_value "$E2E_IDP_ADMIN_SECRET" password 2>/dev/null)"
if [ -z "$admin_user" ] || [ -z "$admin_password" ]; then
  fail "the Secret $E2E_IDP_ADMIN_SECRET has no readable username and password"
  e2e_finish
fi
case "$OUTPUT" in
  *"  user: ${credential%%:*}"*"  password: ${credential#*:}"*) ;;
  *) fail "task access does not print the user and the password of $E2E_MAIL_SECRET, one after the other" ;;
esac
case "$OUTPUT" in
  *"  user: $admin_user"*"  password: $admin_password"*) ;;
  *) fail "task access does not print the user and the password of $E2E_IDP_ADMIN_SECRET, one after the other" ;;
esac
good_header="Authorization: Basic $(printf '%s' "$credential" | base64 | tr -d '\n')"
credential=""
OUTPUT=""

# --- The realm app points at Mailpit --------------------------------------------

if ! admin_headers; then
  fail "the password of $E2E_IDP_ADMIN_SECRET does not open a session on the realm master (status $HTTP_STATUS)"
  e2e_finish
fi
if http_request GET "/admin/realms/$REALM_APP" && [ "$HTTP_STATUS" = 200 ]; then
  for want in '"host":"mailpit"' '"port":"1025"' "\"from\":\"$SENDER\"" '"auth":"false"'; do
    case "$HTTP_BODY" in
      *"$want"*) ;;
      *) fail "the realm $REALM_APP does not have $want in its smtpServer: the setup Job of task up sets it" ;;
    esac
  done
else
  fail "GET /admin/realms/$REALM_APP answered \"${HTTP_STATUS:-nothing}\", 200 expected"
fi

# --- A mail that Keycloak sends, in Mailpit -------------------------------------------

user_name="e32-$(date +%s)"
email="$user_name@user.invalid"

# The users of the realm before the test, to compare after it: a person may have
# registered an account, and the test leaves the realm as it found it.
users_before=""
admin_headers || fail "no session on the realm master to count the users"
if http_request GET "/admin/realms/$REALM_APP/users/count" && [ "$HTTP_STATUS" = 200 ]; then
  users_before="$HTTP_BODY"
else
  fail "GET the number of users of the realm $REALM_APP answered \"${HTTP_STATUS:-nothing}\", 200 expected"
fi

admin_headers || fail "no session on the realm master to make the test user"
user_body="{\"username\":\"$user_name\",\"email\":\"$email\",\"firstName\":\"E32\",\"lastName\":\"Tour\",\"enabled\":true}"
if http_request POST "/admin/realms/$REALM_APP/users" "$user_body" && [ "$HTTP_STATUS" = 201 ]; then
  if http_request GET "/admin/realms/$REALM_APP/users?username=$user_name&exact=true" && [ "$HTTP_STATUS" = 200 ]; then
    user_id="$(json_field id)"
  fi
  [ -n "$user_id" ] || fail "the user $user_name was made, but its identifier cannot be read"
else
  fail "POST the user $user_name in the realm $REALM_APP answered \"${HTTP_STATUS:-nothing}\", 201 expected: $HTTP_BODY"
fi
if [ -z "$user_id" ]; then
  e2e_finish
fi

admin_headers || fail "no session on the realm master to ask for the mail"
if http_request PUT "/admin/realms/$REALM_APP/users/$user_id/execute-actions-email?lifespan=600" '["VERIFY_EMAIL"]' && [ "$HTTP_STATUS" = 204 ]; then
  :
else
  fail "PUT execute-actions-email answered \"${HTTP_STATUS:-nothing}\", 204 expected: Keycloak could not send the mail to mailpit:1025 ($HTTP_BODY)"
fi

mail_headers
arrived=no
waited=0
while [ "$waited" -lt "$MAIL_WAIT_SECONDS" ]; do
  http_request GET "/mail/api/v1/search?query=to:$email" || HTTP_STATUS="none"
  case "$HTTP_BODY" in
    *"$email"*)
      arrived=yes
      break
      ;;
  esac
  sleep "$MAIL_PAUSE_SECONDS"
  waited=$((waited + MAIL_PAUSE_SECONDS))
done
if [ "$arrived" != yes ]; then
  fail "the mail that Keycloak sent to $email does not show in Mailpit within $MAIL_WAIT_SECONDS s"
else
  case "$HTTP_BODY" in
    *"$SENDER"*) ;;
    *) fail "the mail to $email does not come from $SENDER" ;;
  esac
  # The search holds the one mail of the test: its identifier is the last "ID".
  message_id="$(json_field ID)"
  if [ -n "$message_id" ] && http_request GET "/mail/api/v1/message/$message_id" && [ "$HTTP_STATUS" = 200 ]; then
    case "$HTTP_BODY" in
      *"$E2E_HOST:$E2E_GATEWAY_HTTP_PORT/realms/$REALM_APP/"*) ;;
      *) fail "the mail of Keycloak holds no link that starts at $ADDRESS_BASE/realms/$REALM_APP/: the link must open in the browser of the person" ;;
    esac
  else
    fail "the mail of Keycloak cannot be read in Mailpit (identifier \"$message_id\", status \"${HTTP_STATUS:-nothing}\")"
  fi
fi

# --- The user goes, the realm is as task up left it -------------------------------------

admin_headers || fail "no session on the realm master to remove the test user"
if http_request DELETE "/admin/realms/$REALM_APP/users/$user_id" && [ "$HTTP_STATUS" = 204 ]; then
  user_id=""
else
  fail "DELETE the test user answered \"${HTTP_STATUS:-nothing}\", 204 expected"
fi
admin_headers || fail "no session on the realm master to count the users"
if http_request GET "/admin/realms/$REALM_APP/users/count" && [ "$HTTP_STATUS" = 200 ]; then
  [ "$HTTP_BODY" = "$users_before" ] || fail "the realm $REALM_APP holds $HTTP_BODY user(s) after the test, $users_before before: the test must leave the realm as it found it"
fi

e2e_finish
