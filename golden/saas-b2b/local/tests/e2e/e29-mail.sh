#!/usr/bin/env bash
# control: E29
# carries: FR-003, FR-006; ADR-006, condition 2; ADR-014, conditions 4 to 6, 12 and 14
#
# Mailpit runs in the standard profile as ADR-014 wants it, on the
# environment that task up left (spec 001, step 16). In lite there is
# nothing to check here (E14 checks that the lite profile has no object of
# Mailpit), and the test says so. In standard:
# - the Deployment mailpit is available, runs the image of the ADR by digest
#   as UID 65534, and has not restarted;
# - through the gateway, on 127.0.0.1: /mail/readyz answers 200 with no
#   credential (the one open endpoint besides /mail/livez); the interface
#   and the API answer 401 with none and with a wrong one, and 200 with the
#   credential of mail-ui-auth (condition 6, M8 of BENCH-013); /api/readyz
#   still reaches the example (condition 14); the WebSocket of the interface
#   passes the gateway, with the credential, and not without it;
# - a mail sent in SMTP from a pod of the NetworkPolicy, the probe, shows in
#   the API that the gateway serves, under the prefix (the sender stands for
#   Keycloak, which sends in the same way; the mail of Keycloak itself is
#   tried with step 15);
# - condition 4, the NetworkPolicy: the probe reaches 1025 and not 8025;
#   an outsider reaches neither; a pod that carries the name of the server
#   without being selected by the Service reaches no other pod, which is how
#   the test shows that the server pod opens no connection without entering
#   its container, and a pod with no policy reaches the same listener, which
#   shows that the test would see a connection;
# - condition 6: the password is in the environment of the server and in
#   none of its command lines.
# The pods of the test run the image of the server (the node holds it, and it
# carries busybox: nothing else is pulled), under the restricted profile. The
# credential reaches this shell through a pipe and stays in memory; no
# message prints it, and it is never an argument of a command.
set -uo pipefail

# shellcheck disable=SC1091 # lib/e2e.sh is checked on its own
. "$(dirname -- "${BASH_SOURCE[0]}")/lib/e2e.sh"

ns="$E2E_APP_NAMESPACE"
probe="e29-probe"
outsider="e29-outsider"
twin="e29-twin"
listener="e29-listener"
listener_port=7000
mail_user="$E2E_MAIL_USER"

cleanup() {
  kube_e2e --namespace "$ns" delete pod "$probe" "$outsider" "$twin" "$listener" --ignore-not-found --wait=false >/dev/null 2>&1 || :
}
trap cleanup EXIT

kube_ns() {
  kube_e2e --namespace "$ns" "$@"
}

[ -n "${E2E_PROFILE:-}" ] || must_succeed up || e2e_finish
profile="$(profile_of_output)"
case "$profile" in
  lite)
    printf 'note: profile lite, no mail server in it: nothing to check (E14 checks its absence).\n'
    e2e_finish
    ;;
  standard) ;;
  *)
    fail "the output of task up announces no profile (\"Profile: lite\" or \"Profile: standard\")"
    show_output
    e2e_finish
    ;;
esac

# test_pod NAME LABELS COMMAND: the manifest of a pod of the test on the
# standard output, under the restricted profile, with the image of the
# server. LABELS is the YAML of the labels, one "key: value" per entry
# separated by "; ".
test_pod() {
  local labels="$2" entry
  printf 'apiVersion: v1\nkind: Pod\nmetadata:\n  name: %s\n  labels:\n' "$1"
  while [ -n "$labels" ]; do
    entry="${labels%%;*}"
    printf '    %s\n' "$entry"
    case "$labels" in
      *";"*) labels="${labels#*;}"; labels="${labels# }" ;;
      *) labels="" ;;
    esac
  done
  printf 'spec:\n  automountServiceAccountToken: false\n  enableServiceLinks: false\n  terminationGracePeriodSeconds: 1\n'
  printf '  securityContext:\n    runAsNonRoot: true\n    runAsUser: 65534\n    runAsGroup: 65534\n    seccompProfile:\n      type: RuntimeDefault\n'
  printf '  containers:\n    - name: main\n      image: %s\n      command: %s\n' "$image" "$3"
  printf '      securityContext:\n        allowPrivilegeEscalation: false\n        readOnlyRootFilesystem: true\n        capabilities:\n          drop: [ALL]\n'
}

idle='["sh", "-c", "trap '"'"'exit 0'"'"' TERM; while :; do sleep 1; done"]'
# A listener on a port of its own, which any connection finds open: the
# control that shows a pod can connect when nothing stops it.
listen='["sh", "-c", "trap '"'"'exit 0'"'"' TERM; while :; do nc -l -p '"$listener_port"' </dev/null >/dev/null 2>&1; done"]'

# reaches POD HOST PORT: succeeds when a TCP connection from POD to HOST:PORT
# opens within three seconds. nc ends at once on the end of its input.
# shellcheck disable=SC2016 # expanded by the shell of the pod
reaches() {
  kube_ns exec "$1" -- sh -c 'nc -w 3 "$1" "$2" </dev/null >/dev/null 2>&1' sh "$2" "$3" >/dev/null 2>&1
}

# --- The server that task up left ---------------------------------------------

if ! kube_ns rollout status "deployment/$E2E_MAIL_DEPLOYMENT" --timeout=120s >/dev/null 2>&1; then
  fail "the Deployment $E2E_MAIL_DEPLOYMENT is not available in $ns: task up applies the mail layer of the standard profile (spec 001, T152; ADR-014)"
  e2e_finish
fi
image="$(kube_ns get deployment "$E2E_MAIL_DEPLOYMENT" --output 'jsonpath={.spec.template.spec.containers[?(@.name=="mailpit")].image}')"
case "$image" in
  docker.io/axllent/mailpit:v*@sha256:????????????????????????????????????????????????????????????????) ;;
  *)
    fail "the Deployment $E2E_MAIL_DEPLOYMENT runs \"$image\"; ADR-014 wants docker.io/axllent/mailpit by tag and digest (condition 1)"
    e2e_finish
    ;;
esac
selector="app.kubernetes.io/name=mailpit,app.kubernetes.io/component=server"
uid="$(kube_ns get pods --selector "$selector" --output 'jsonpath={.items[0].spec.securityContext.runAsUser}')"
[ "$uid" = 65534 ] || fail "the pod of Mailpit runs as UID '$uid', 65534 expected (ADR-014, condition 3)"
restarts="$(kube_ns get pods --selector "$selector" --output 'jsonpath={.items[*].status.containerStatuses[*].restartCount}')"
[ "$restarts" = 0 ] || fail "the container of Mailpit restarted, restart counts: '$restarts'"

# --- Through the gateway ---------------------------------------------------------

if ! credential="$(mail_credential)" || [ -z "$credential" ]; then
  fail "the Secret $E2E_MAIL_SECRET has no readable key $E2E_MAIL_KEY"
  e2e_finish
fi
good_header="Authorization: Basic $(printf '%s' "$credential" | base64 | tr -d '\n')"
wrong_header="Authorization: Basic $(printf '%s' "${mail_user}:not-the-password" | base64 | tr -d '\n')"
unset credential

if ! wait_http GET /mail/readyz 200 60; then
  fail "GET /mail/readyz through the gateway does not answer 200 within 60 s (status $HTTP_STATUS): the health endpoints follow MP_WEBROOT and need no credential (ADR-014, condition 14)"
fi
for path in /mail/ /mail/api/v1/messages /mail/api/v1/info; do
  http_request GET "$path" || HTTP_STATUS="none"
  [ "$HTTP_STATUS" = 401 ] || fail "GET $path with no credential answers $HTTP_STATUS, 401 expected (ADR-014, conditions 5 and 6)"
  E2E_REQUEST_HEADER="$wrong_header" http_request GET "$path" || HTTP_STATUS="none"
  [ "$HTTP_STATUS" = 401 ] || fail "GET $path with a wrong credential answers $HTTP_STATUS, 401 expected (ADR-014, condition 6)"
done
E2E_REQUEST_HEADER="$good_header" http_request GET /mail/api/v1/messages || HTTP_STATUS="none"
[ "$HTTP_STATUS" = 200 ] || fail "GET /mail/api/v1/messages with the credential of $E2E_MAIL_SECRET answers $HTTP_STATUS, 200 expected (ADR-014, condition 6)"
case "$HTTP_BODY" in
  *'"messages"'*) ;;
  *) fail "GET /mail/api/v1/messages with the credential does not answer the list of messages of Mailpit" ;;
esac
if ! wait_http GET /api/readyz 200 60; then
  fail "GET /api/readyz does not reach the example any more (status $HTTP_STATUS): the prefix /mail must leave /api to it (ADR-014, condition 14)"
fi

# --- A mail, from a pod the policy admits -------------------------------------------

mark="e29-$(date +%s)"
if ! { test_pod "$probe" "app.kubernetes.io/name: mail-probe" "$idle" | kube_ns create -f - >/dev/null &&
  test_pod "$outsider" "app.kubernetes.io/name: e29-outsider" "$idle" | kube_ns create -f - >/dev/null &&
  test_pod "$twin" "app.kubernetes.io/name: mailpit; app.kubernetes.io/component: e29-twin" "$idle" | kube_ns create -f - >/dev/null &&
  test_pod "$listener" "app.kubernetes.io/name: e29-listener" "$listen" | kube_ns create -f - >/dev/null; }; then
  fail "the pods of the test were not created; the messages of kubectl are above"
  e2e_finish
fi
if ! kube_ns wait --for=condition=Ready "pod/$probe" "pod/$outsider" "pod/$twin" "pod/$listener" --timeout=120s >/dev/null; then
  fail "the pods of the test are not ready within 120 s"
  e2e_finish
fi

# shellcheck disable=SC2016 # expanded by the shell of the pod
if ! kube_ns exec "$probe" -- sh -c 'printf "From: e29@sender.invalid\nTo: e29@user.invalid\nSubject: %s\n\nA mail of E29.\n" "$1" | /mailpit sendmail -S mailpit:1025 -f e29@sender.invalid e29@user.invalid' sh "$mark" >/dev/null 2>&1; then
  fail "the probe could not send a mail to mailpit:1025 (ADR-014, condition 4: the senders reach the SMTP)"
fi
arrived=no
waited=0
while [ "$waited" -lt 30 ]; do
  E2E_REQUEST_HEADER="$good_header" http_request GET /mail/api/v1/messages || HTTP_STATUS="none"
  case "$HTTP_BODY" in
    *"$mark"*)
      arrived=yes
      break
      ;;
  esac
  sleep 2
  waited=$((waited + 2))
done
[ "$arrived" = yes ] || fail "the mail sent from the probe does not show in the API of Mailpit through the gateway within 30 s"
E2E_REQUEST_HEADER="$good_header" http_request DELETE /mail/api/v1/messages >/dev/null 2>&1 || :

# --- The WebSocket of the interface, through the gateway -------------------------

# websocket_status AUTH_HEADER: the status line of an Upgrade request to the
# events of the interface, read by bash through /dev/tcp. The Origin is the
# host of the route, which the server compares to Host.
websocket_status() {
  local ws_key
  # Sixteen bytes, as RFC 6455 wants, drawn here: a literal key would be
  # flagged as a secret by gitleaks, which takes the key of the RFC for one.
  ws_key="$(printf '%s' "e29-websocket-0123" | head -c 16 | base64)"
  (
    exec 3<>"/dev/tcp/127.0.0.1/$E2E_GATEWAY_HTTP_PORT" || exit 1
    printf 'GET /mail/api/events HTTP/1.1\r\nHost: %s\r\nOrigin: http://%s\r\n%sUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n' \
      "$E2E_HOST" "$E2E_HOST" "${1:+$1$'\r\n'}" "$ws_key" >&3
    IFS= read -r -t 10 line <&3 || true
    printf '%s' "${line%$'\r'}"
  ) 2>/dev/null
}
status="$(websocket_status "$good_header")"
case "$status" in
  "HTTP/1.1 101"*) ;;
  *) fail "the WebSocket of the interface, with the credential, does not pass the gateway: '$status' instead of 101 (ADR-014, condition 14)" ;;
esac
status="$(websocket_status "")"
case "$status" in
  "HTTP/1.1 401"*) ;;
  *) fail "the WebSocket of the interface with no credential must get 401, got '$status' (ADR-014, condition 6)" ;;
esac

# --- Condition 4: the NetworkPolicy -------------------------------------------------

reaches "$probe" mailpit 1025 || fail "the probe, which the NetworkPolicy admits, does not reach mailpit on 1025"
reaches "$probe" mailpit 8025 && fail "the probe reaches mailpit on 8025: only the proxy of the gateway may (ADR-014, condition 4)"
reaches "$outsider" mailpit 1025 && fail "a pod that the NetworkPolicy does not admit reaches mailpit on 1025 (ADR-014, condition 4)"
reaches "$outsider" mailpit 8025 && fail "a pod that the NetworkPolicy does not admit reaches mailpit on 8025 (ADR-014, condition 4)"

listener_ip="$(kube_ns get pod "$listener" --output 'jsonpath={.status.podIP}')"
reaches "$outsider" "$listener_ip" "$listener_port" || fail "a pod with no policy cannot reach the listener of the test, so the refusal below proves nothing"
reaches "$twin" "$listener_ip" "$listener_port" && fail "a pod under the NetworkPolicy of the server reaches another pod: the server pod must open no connection (ADR-014, condition 4)"

twin_ip="$(kube_ns get pod "$twin" --output 'jsonpath={.status.podIP}')"
endpoints="$(kube_ns get endpoints mailpit --output 'jsonpath={.subsets[*].addresses[*].ip}')"
case " $endpoints " in
  *" $twin_ip "*) fail "the Service mailpit selects the test pod that carries the name of the server alone: it must select the component server too" ;;
esac

# --- Condition 6: the password in the environment, in no command line ---------------

# shellcheck disable=SC2016 # expanded by the shell of the pod
counts="$(kube_ns exec "deployment/$E2E_MAIL_DEPLOYMENT" -- sh -c 'p="${MP_UI_AUTH#*:}"; [ -n "$p" ] || { echo unset; exit 0; }; echo "$(tr "\000" "\n" </proc/1/environ | grep -c -F -- "$p") $(tr "\000" "\n" </proc/1/cmdline | grep -c -F -- "$p")"' 2>&1 | tr -d '\r')"
case "$counts" in
  "1 0") ;;
  unset) fail "MP_UI_AUTH is not set in the container of Mailpit" ;;
  *) fail "the password of $E2E_MAIL_SECRET should be once in the environment and never in the command line of Mailpit (ADR-014, condition 6), got: '$counts'" ;;
esac

e2e_finish
