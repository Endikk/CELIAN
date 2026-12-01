#!/usr/bin/env bash
# The identity layer of the local cluster, Keycloak in the standard profile
# (spec 001, step 15; ADR-013, conditions 7, 9 and 15; contracts/task-cli.md).
# task up runs it for the standard profile alone.
#
# Usage: bash local/scripts/identity.sh check
#        bash local/scripts/identity.sh database
#        bash local/scripts/identity.sh ready PORT
#   check     the files of the layer are there; calls no kubectl and creates
#             nothing: task up runs it before it creates the cluster
#   database  makes the role and the database keycloak in Postgres, each time
#             and without harm (local/identity/database.sh, run inside the
#             container of Postgres). The password of the role goes from the
#             Secret idp-db to that script through a pipe: never an argument, a
#             variable, a file or the output. Runs once Postgres answers, and
#             while the init container of Keycloak waits for exactly this
#   ready     waits for the StatefulSet keycloak, then until the gateway, on
#             127.0.0.1 and the port PORT, answers 200 for the discovery
#             document of the realm app; then runs the setup Job (brute-force
#             detection on the realm master, ADR-013, condition 7), waits for
#             it and removes it
# The Secrets idp-admin and idp-db come before, from local/scripts/secrets.sh.
# Every kubectl call goes through kube of lib/local-env.sh (S19). Nothing here
# creates or removes a container, a network or a volume of the engine.
set -euo pipefail

here="${BASH_SOURCE[0]}"
case "$here" in
  */*) here="${here%/*}" ;;
  *) here="." ;;
esac
# shellcheck disable=SC1091 # lib/local-env.sh is checked on its own
. "$here/lib/local-env.sh"
root="$(CDPATH='' cd -- "$here/../.." && pwd -P)"

readonly DATABASE_SCRIPT="$root/local/identity/database.sh"
readonly SETUP_FILE="$root/local/identity/setup/job.yaml"
readonly SETUP_JOB="idp-setup"
readonly DB_SECRET="idp-db"
readonly DATABASE_POD="postgres-0"
readonly DATABASE_CONTAINER="postgres"
readonly DATABASE_SERVICE="postgres"
readonly IDP_STATEFULSET="keycloak"
# The node pulls 265.1 MB through the mirror at the first start (ADR-013), the
# JVM starts in 25.7 s on a median (BENCH-012, M1), and imports the realm.
readonly ROLLOUT_WAIT="420s"
# How long the gateway gets to answer the discovery document, and the pause and
# the read bound of the requests.
readonly DISCOVERY_PATH="/realms/app/.well-known/openid-configuration"
readonly GATEWAY_SECONDS=120
readonly GATEWAY_PAUSE_SECONDS=2
readonly GATEWAY_READ_SECONDS=5
readonly GATEWAY_HOST="localhost"
# Longer than activeDeadlineSeconds of the Job (240 s), so that the Job states
# its own failure first.
readonly SETUP_SECONDS=260
readonly POLL_SECONDS=2

die() {
  printf 'identity: %s\n' "$1" >&2
  exit 1
}

kube_ns() {
  kube --namespace "$APP_NAMESPACE" "$@"
}

check() {
  local file
  for file in local/identity/kustomization.yaml local/identity/statefulset.yaml local/identity/service.yaml \
    local/identity/service-discovery.yaml local/identity/network-policy.yaml local/identity/httproute.yaml \
    local/identity/realm/app.json local/identity/setup/job.yaml local/identity/database.sh; do
    [ -f "$root/$file" ] || die "$file is missing. Restore it from the repository. Nothing was applied."
  done
}

database() {
  check
  kube_ns get secret "$DB_SECRET" >/dev/null 2>&1 ||
    die "the Secret $DB_SECRET is missing: task up creates it before the layer. Run task up again."
  # The password goes from the Secret, decoded by kubectl, to the standard input
  # of the script in the pod. The text of the script is an argument, and holds
  # no secret.
  kube_ns get secret "$DB_SECRET" --output 'go-template={{index .data "password" | base64decode}}' |
    kube_ns exec --stdin "$DATABASE_POD" --container "$DATABASE_CONTAINER" -- \
      bash -c "$(cat "$DATABASE_SCRIPT")" identity-database "$DATABASE_SERVICE" ||
    die "the role and the database keycloak were not made; the messages above come from Postgres. Look at its log: kubectl --kubeconfig $KUBECONFIG_FILE --context $KUBE_CONTEXT --namespace $APP_NAMESPACE logs $DATABASE_POD."
  printf 'Identity: the role and the database keycloak are in Postgres.\n'
}

# http_status PORT PATH: the status code that GET PATH gets on 127.0.0.1:PORT
# under the Host of the routes, read by bash itself through /dev/tcp (no
# curl); fails without an HTTP answer.
http_status() {
  local line
  line="$(
    exec 3<>"/dev/tcp/127.0.0.1/$1" || exit 1
    printf 'GET %s HTTP/1.1\r\nHost: %s\r\nConnection: close\r\n\r\n' "$2" "$GATEWAY_HOST" >&3
    IFS= read -r -t "$GATEWAY_READ_SECONDS" first <&3 || exit 1
    printf '%s' "$first"
  )" 2>/dev/null || return 1
  [[ $line =~ ^HTTP/1\.[01]\ ([0-9][0-9][0-9]) ]] || return 1
  printf '%s' "${BASH_REMATCH[1]}"
}

wait_discovery() {
  local waited=0 code=""
  while :; do
    code="$(http_status "$1" "$DISCOVERY_PATH")" || code=""
    [ "$code" = 200 ] && return 0
    [ "$waited" -lt "$GATEWAY_SECONDS" ] ||
      die "the gateway does not answer 200 for $DISCOVERY_PATH on 127.0.0.1:$1 within $GATEWAY_SECONDS s (last answer: ${code:-none}). Look at Keycloak: kubectl --kubeconfig $KUBECONFIG_FILE --context $KUBE_CONTEXT --namespace $APP_NAMESPACE logs statefulset/$IDP_STATEFULSET."
    sleep "$GATEWAY_PAUSE_SECONDS"
    waited=$((waited + GATEWAY_PAUSE_SECONDS))
  done
}

remove_setup() {
  kube_ns delete job "$SETUP_JOB" --ignore-not-found --wait=true >/dev/null
}

# run_setup: the Job that turns brute-force detection on in the realm master.
run_setup() {
  local status deadline
  remove_setup || die "the previous setup Job could not be removed; the messages of kubectl are above."
  kube create -f "$SETUP_FILE" >/dev/null || die "the setup Job was not created; the messages of kubectl are above."
  deadline=$((SECONDS + SETUP_SECONDS))
  while :; do
    status="$(kube_ns get job "$SETUP_JOB" --output 'jsonpath={.status.succeeded}/{.status.failed}')" ||
      die "cannot read the setup Job; the messages of kubectl are above."
    case "$status" in
      1/*) break ;;
      */1)
        kube_ns logs "job/$SETUP_JOB" >&2 || :
        remove_setup || :
        die "the setup Job failed: brute-force detection is not on in the realm master (ADR-013, condition 7); its log is above. Run task down, then task up."
        ;;
    esac
    if [ "$SECONDS" -ge "$deadline" ]; then
      remove_setup || :
      die "the setup Job gave no answer within $SETUP_SECONDS s. Run task down, then task up."
    fi
    sleep "$POLL_SECONDS"
  done
  remove_setup || die "the setup Job ended, but could not be removed; the messages of kubectl are above."
}

ready() {
  local port="${1:-}"
  [[ $port =~ ^[0-9]+$ ]] || die "usage: bash local/scripts/identity.sh ready PORT"
  kube_ns rollout status "statefulset/$IDP_STATEFULSET" --timeout="$ROLLOUT_WAIT" >/dev/null ||
    die "Keycloak is not ready within $ROLLOUT_WAIT. Look at its pod: kubectl --kubeconfig $KUBECONFIG_FILE --context $KUBE_CONTEXT --namespace $APP_NAMESPACE describe pod ${IDP_STATEFULSET}-0."
  wait_discovery "$port"
  run_setup
  printf 'Identity: Keycloak answers the discovery document of the realm app through the gateway, brute-force detection is on in master.\n'
  printf 'Keycloak: http://%s:%s/realms/app (console: http://%s:%s/admin/)\n' "$GATEWAY_HOST" "$port" "$GATEWAY_HOST" "$port"
}

case "${1:-}" in
  check) check ;;
  database) database ;;
  ready) ready "${2:-}" ;;
  *) die "usage: bash local/scripts/identity.sh check | database | ready PORT" ;;
esac
