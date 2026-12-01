#!/usr/bin/env bash
# control: E30
# carries: FR-006, FR-017; ADR-013, conditions 6 and 15
#
# A cluster born in the lite profile and started again in the standard one gets
# its identity layer (ADR-013, condition 15): the scripts of initialization of
# the image of Postgres only run on an empty volume, so the role and the
# database of Keycloak are made by a step of task up, on the volume that the lite
# profile already filled.
# - task down, then PROFILE=lite task up: no Secret idp-admin nor idp-db, no
#   StatefulSet keycloak, no role keycloak in Postgres;
# - a row written in the database app, as the user of db-auth, in that lite cluster;
# - PROFILE=standard task up on the same cluster: both Secrets are created, the
#   role keycloak and its database exist, Keycloak answers its discovery document
#   through the gateway, and the row of the lite cluster is still there (the
#   volume was kept, not replaced);
# - PROFILE=lite task up again: Keycloak stays, nothing of it is removed (the
#   lite profile removes nothing), and the Secrets are kept.
# The test needs a memory that the standard profile accepts, and skips itself,
# saying so, when the engine declares less. It ends with task down.
# shellcheck disable=SC2034 # E2E_REQUEST_* are read by lib/e2e.sh
set -uo pipefail
# shellcheck disable=SC1091 # lib/e2e.sh is checked on its own
. "$(dirname -- "${BASH_SOURCE[0]}")/lib/e2e.sh"

readonly PROBE_TABLE="e2e_probe_e30"

# Only the series of the standard profile runs it: the series of the lite
# profile (job e2e-lite) has no business with a standard start.
if [ "${PROFILE:-}" != standard ]; then
  printf 'note: PROFILE is "%s", not standard: E30 runs in the series of the standard profile.\n' "${PROFILE:-}"
  e2e_finish
  # e2e_finish returns when nothing failed: stop here (E15-20).
  exit 0
fi

must_succeed down || e2e_finish
PROFILE=lite run_task up
if [ "$STATUS" -ne 0 ]; then
  fail "PROFILE=lite task up failed"
  show_output
  e2e_finish
fi
adopt_profile
[ "$E2E_PROFILE" = lite ] || fail "PROFILE=lite task up announced the profile \"$E2E_PROFILE\""

for secret in $E2E_IDP_SECRETS; do
  if kube_e2e -n "$E2E_APP_NAMESPACE" get secret "$secret" >/dev/null 2>&1; then
    fail "the lite profile created the Secret $secret"
  fi
done
if kube_e2e -n "$E2E_APP_NAMESPACE" get statefulset keycloak >/dev/null 2>&1; then
  fail "the lite profile runs a StatefulSet keycloak"
fi
role_count="$(db_query db-superuser postgres "SELECT count(*) FROM pg_roles WHERE rolname = '$E2E_IDP_DB_USER'" 2>/dev/null)"
[ "$role_count" = 0 ] || fail "the lite cluster holds the role $E2E_IDP_DB_USER (count \"$role_count\")"

mark="e30-$(date +%s)"
if ! db_query db-auth app "CREATE TABLE IF NOT EXISTS $PROBE_TABLE (mark text); INSERT INTO $PROBE_TABLE VALUES ('$mark')" >/dev/null; then
  fail "could not write a row as the user of db-auth in the lite cluster"
  e2e_finish
fi

PROFILE=standard run_task up
if [ "$STATUS" -ne 0 ]; then
  if printf '%s' "$OUTPUT" | grep -q "the standard profile needs"; then
    printf 'note: the engine declares too little memory for the standard profile: E30 does not apply here.\n'
    db_query db-auth app "DROP TABLE IF EXISTS $PROBE_TABLE" >/dev/null || :
    must_succeed down
    e2e_finish
  fi
  fail "PROFILE=standard task up failed on the cluster that the lite profile made"
  show_output
  e2e_finish
fi
adopt_profile
[ "$E2E_PROFILE" = standard ] || fail "PROFILE=standard task up announced the profile \"$E2E_PROFILE\""

for secret in $E2E_IDP_SECRETS; do
  kube_e2e -n "$E2E_APP_NAMESPACE" get secret "$secret" >/dev/null 2>&1 || fail "the Secret $secret is missing after the standard task up on the lite cluster"
done
role="$(db_query db-superuser postgres "SELECT rolcanlogin, rolsuper FROM pg_roles WHERE rolname = '$E2E_IDP_DB_USER'" 2>/dev/null)"
[ "$role" = "t|f" ] || fail "the role $E2E_IDP_DB_USER has the attributes \"$role\" (login|superuser) after the standard task up; t|f expected"
database="$(db_query db-superuser postgres "SELECT count(*) FROM pg_database WHERE datname = 'keycloak'" 2>/dev/null)"
[ "$database" = 1 ] || fail "the database keycloak is missing after the standard task up on the lite cluster"
if http_request GET /realms/app/.well-known/openid-configuration && [ "$HTTP_STATUS" = 200 ]; then
  printf 'note: Keycloak answers its discovery document in the cluster that the lite profile made.\n'
else
  fail "the discovery document of Keycloak answered \"${HTTP_STATUS:-nothing}\" after the standard task up on the lite cluster"
fi
read_back="$(db_query db-auth app "SELECT mark FROM $PROBE_TABLE WHERE mark = '$mark'" 2>&1)" || read_back=""
[ "$read_back" = "$mark" ] || fail "the row written in the lite cluster is not read after the standard task up (got \"$read_back\"): the volume was not kept"

# Back to the lite profile: it removes nothing, and the Secrets are kept.
before="$(secret_value "$E2E_IDP_DB_SECRET" password | sha256_stdin)"
PROFILE=lite run_task up
if [ "$STATUS" -ne 0 ]; then
  fail "PROFILE=lite task up failed on the cluster that the standard profile completed"
  show_output
else
  after="$(secret_value "$E2E_IDP_DB_SECRET" password | sha256_stdin)"
  [ "$before" = "$after" ] || fail "the password of $E2E_IDP_DB_SECRET changed at the task up of the lite profile"
fi

db_query db-auth app "DROP TABLE IF EXISTS $PROBE_TABLE" >/dev/null || printf 'E30: could not drop the table %s.\n' "$PROBE_TABLE"
must_succeed down

e2e_finish
