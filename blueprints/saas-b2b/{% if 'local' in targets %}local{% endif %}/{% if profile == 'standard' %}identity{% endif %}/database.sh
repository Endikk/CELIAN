#!/usr/bin/env bash
# The role and the database of Keycloak in the Postgres of the stack (ADR-013,
# conditions 9 and 15; ADR-012, conditions 3 and 8). It is run inside the
# container of Postgres by local/scripts/identity.sh, as the argument of
# bash -c, and never on the machine of the user: the password of the role comes
# on the standard input, from the Secret idp-db through a pipe, and the
# password of the superuser is read from the files of db-superuser that the pod
# mounts. Neither reaches an argument, a file of the machine or the output.
#
# The scripts of initialization of the image of Postgres only run on an empty
# volume, so a cluster born in the lite profile and started again in the standard
# one has no such role: this script makes it, and runs on each task up, so that it
# is idempotent. The role exists once, without superuser, creation of databases,
# creation of roles, replication or bypass of row security; its password is the
# one of the Secret, set again each time. The database belongs to the role, and
# nobody else may connect to it.
#
# Usage: bash -c "$(cat local/identity/database.sh)" identity-database HOST
#   HOST  the Service of Postgres, which the superuser reaches by its address
set -euo pipefail

host="${1:?usage: identity-database HOST, with the password of the role on the standard input}"

# The password comes without a final line feed (go-template, no newline): read then
# returns a failure at the end of the input, with the password in pass all the same.
IFS= read -r pass || :
if [ -z "$pass" ]; then
  echo "identity-database: the standard input holds no password for the role keycloak." >&2
  exit 1
fi
PGPASSWORD="$(cat /run/secrets/db-superuser/password)"
export PGPASSWORD
superuser="$(cat /run/secrets/db-superuser/username)"

# run [ARG...]: psql as the superuser, on the database postgres, through the
# Service; without ARG, it reads the SQL on its standard input.
run() {
  psql --host="$host" --port=5432 --username="$superuser" --dbname=postgres --no-password --no-psqlrc \
    --quiet --tuples-only --no-align --set=ON_ERROR_STOP=1 "$@"
}

printf '%s\n' "DO \$\$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'keycloak') THEN CREATE ROLE keycloak LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS; END IF; END \$\$;" | run
printf "ALTER ROLE keycloak WITH PASSWORD '%s';\n" "$pass" | run
if [ "$(run --command "SELECT 1 FROM pg_database WHERE datname = 'keycloak'")" != 1 ]; then
  run --command "CREATE DATABASE keycloak OWNER keycloak"
fi
run --command "REVOKE CONNECT ON DATABASE keycloak FROM PUBLIC"
echo "identity-database: the role and the database keycloak are in place."
