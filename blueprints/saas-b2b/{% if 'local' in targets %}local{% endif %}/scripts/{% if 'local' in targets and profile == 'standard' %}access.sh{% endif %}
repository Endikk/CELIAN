#!/usr/bin/env bash
# The addresses and the local credentials of the started local environment
# (task access; spec 001, guided tour, T154; ADR-013 and ADR-014).
#
# Usage: bash local/scripts/access.sh PORT
#   PORT  the host port of the gateway (GATEWAY_HTTP_PORT of local/tasks/local.yml)
# Prints, one per line: the front, the API and its readiness; when the cluster
# runs Mailpit (standard profile), its address with the user and the password of
# the Secret mail-ui-auth; when it runs Keycloak (standard profile), the address
# of its console with the user and the password of the Secret idp-admin, and the
# account page of the realm app. In the lite profile the two components do not
# exist, and nothing of them is printed.
#
# This is the one command that prints a credential, because the person who
# follows the guided tour asks for it. It reads each one from its Secret, in
# memory, and prints it on the standard output, in the terminal: never to a
# file, never as an argument of a command (kube reads the Secret through a
# template of its own, and the value comes back through a pipe), never in a
# trace. The whole text is built before the first line is written, so that a
# Secret that cannot be read prints no credential at all. Every call of the
# cluster goes through kube of lib/local-env.sh (S19); nothing is created,
# changed or removed. A cluster that does not answer, or no kubeconfig, ends
# with one sentence on the standard error and a non-zero status.
set -euo pipefail

here="${BASH_SOURCE[0]}"
case "$here" in
  */*) here="${here%/*}" ;;
  *) here="." ;;
esac
# shellcheck disable=SC1091 # lib/local-env.sh is checked on its own
. "$here/lib/local-env.sh"

readonly GATEWAY_HOST="localhost"
readonly MAIL_DEPLOYMENT="mailpit"
readonly MAIL_SECRET="mail-ui-auth"
readonly MAIL_KEY="mp-ui-auth"
readonly IDP_STATEFULSET="keycloak"
readonly IDP_SECRET="idp-admin"
readonly IDP_REALM="app"
readonly PROBE_SECONDS=10

die() {
  printf 'access: %s\n' "$1" >&2
  exit 1
}

kube_ns() {
  kube --namespace "$APP_NAMESPACE" "$@"
}

# found KIND NAME: succeeds when the object exists in the namespace of the
# application. The cluster answered a moment ago: a read that fails now stops
# the task, instead of reading as an absent component.
found() {
  local listed
  listed="$(kube_ns get "$1" "$2" --ignore-not-found --output name 2>/dev/null)" ||
    die "the cluster stopped answering while it read $1 $2. Run task up."
  [ -n "$listed" ]
}

# secret_value NAME KEY: the decoded value of KEY in the Secret NAME, on the
# standard output, without a line feed.
secret_value() {
  local value
  value="$(kube_ns get secret "$1" --output "go-template={{index .data \"$2\" | base64decode}}" 2>/dev/null)" ||
    die "the Secret $1 cannot be read in the namespace $APP_NAMESPACE. Run task up."
  [ -n "$value" ] || die "the Secret $1 holds no value under $2. Run task down, then task up."
  printf '%s' "$value"
}

port="${1:-}"
[[ $port =~ ^[0-9]+$ ]] || die "usage: bash local/scripts/access.sh PORT"

[ -f "$KUBECONFIG_FILE" ] ||
  die "no kubeconfig at $KUBECONFIG_FILE: the cluster $CLUSTER_NAME does not exist. Run task up."
kube --request-timeout="${PROBE_SECONDS}s" get namespace "$APP_NAMESPACE" --output name >/dev/null 2>&1 ||
  die "the cluster $CLUSTER_NAME does not answer, or the namespace $APP_NAMESPACE is not there. Run task up."

base="http://$GATEWAY_HOST:$port"
nl=$'\n'
text="Front: $base/${nl}API: $base/api/${nl}API readiness: $base/api/readyz"
secrets_printed=no

if found deployment "$MAIL_DEPLOYMENT"; then
  mail_credential="$(secret_value "$MAIL_SECRET" "$MAIL_KEY")"
  text="$text${nl}Mailpit: $base/mail/${nl}  user: ${mail_credential%%:*}${nl}  password: ${mail_credential#*:}"
  mail_credential=""
  secrets_printed=yes
fi

if found statefulset "$IDP_STATEFULSET"; then
  idp_user="$(secret_value "$IDP_SECRET" username)"
  idp_pass="$(secret_value "$IDP_SECRET" password)"
  text="$text${nl}Keycloak console: $base/admin/${nl}  user: $idp_user${nl}  password: $idp_pass"
  text="$text${nl}Account page of the realm $IDP_REALM: $base/realms/$IDP_REALM/account"
  idp_pass=""
  secrets_printed=yes
fi

printf '%s\n' "$text"
text=""
if [ "$secrets_printed" = yes ]; then
  printf 'The credentials come from the Secrets of the cluster and are printed here only: no file holds them.\n'
fi
