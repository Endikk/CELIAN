#!/usr/bin/env bash
# control: P08
# carries: FR-001, FR-016; contracts/task-cli.md (registre lent ou injoignable, premier démarrage sans réseau)
#
# The wait for a rollout that pulls an image (local/scripts/lib/pull-wait.sh,
# T127, and E17-1) ends in a bounded time, follows the pull while it moves, and
# says why it stops:
# - a rollout that completes returns at once and prints nothing;
# - a pull error (ErrImagePull, ImagePullBackOff) that lasts
#   PULL_ERROR_SECONDS stops the task: the message names the image, its
#   registry (docker.io when the image names none) and says that the first
#   start needs the network, and asks to run task up again;
# - a pull error that clears before that delay does not stop it, and neither
#   does one that lasts while bytes keep arriving (the mirror or the node
#   receives more than PULL_PROGRESS_BYTES between two looks);
# - a container that waits for its image does not stop the wait while the pull
#   progresses (bytes received, or a pull that completes), however long it
#   takes; it stops after PULL_STALL_SECONDS without progress, and the message
#   names the step, the image and the registry; PULL_CEILING_SECONDS ends the
#   wait whatever the progress;
# - a wait where no container waits for an image keeps the limit its caller
#   gives, and what the kubelet does for a container that restarts (an image
#   already present on the machine) is no progress;
# - pull_extends gives the waits that poll something else than a rollout (the
#   gateway, behind a proxy that pulls its image) the same patience;
# - the waits of the scripts are bounded by named constants, none of them
#   hides a bare number (checked on platform.sh, flux.sh, app.sh, identity.sh
#   and cache.sh: each rollout wait goes through wait_rollout, with its step).
# kubectl is replaced by a function that answers from the case; the clock,
# sleep and the byte counter are replaced too, so that the control runs in no
# time and touches no cluster. The case numbers poll after poll: nothing is
# simulated by the wall clock.
set -uo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)"
lib="$root/local/scripts/lib/pull-wait.sh"
env_lib="$root/local/scripts/lib/local-env.sh"
failures=0
cases=0

fail() {
  failures=$((failures + 1))
  printf 'FAIL: %s\n' "$1"
}

if [ ! -f "$lib" ]; then
  printf 'local/scripts/lib/pull-wait.sh is missing: the waits of task up do not name a registry that fails to answer (spec 001, T127).\n'
  exit 1
fi

work="$(mktemp -d)" || exit 2
trap 'rm -rf "${work:?}"' EXIT

# The case, read by the functions below: ROLLOUT_AFTER is the poll from which
# the rollout completes (0 never), PODS the lines "<reason> <image>" that
# kubectl prints for the containers, PODS_UNTIL the last poll that shows
# them (0 always). BYTES_UNTIL: 0 no byte counter, N a counter that grows by
# 2 MiB at each poll up to poll N. PULLED_EVERY: a pull completes every N
# polls (0 none), PULLED_MAX times. CRASHLOOP=1: a container restarts at each
# poll, its image already on the machine.
ROLLOUT_AFTER=0
PODS=""
PODS_UNTIL=0
BYTES_UNTIL=0
PULLED_EVERY=0
PULLED_MAX=5
CRASHLOOP=0
readonly FOREVER=999999

# shellcheck disable=SC1090,SC1091 # the libraries are checked on their own
. "$env_lib"
# shellcheck disable=SC1090 # the library is checked on its own
. "$lib"

# The real byte counter, kept for case 17.
real_pull_bytes="$(declare -f pull_bytes)"

# The library calls kube, die, sleep, pull_clock and pull_bytes; each is
# replaced.
polls() { wc -l <"$work/polls" | tr -d ' '; }
add_poll() { printf 'x\n' >>"$work/polls"; }
events_now() {
  local n count i=0
  n="$(polls)"
  if [ "$PULLED_EVERY" -gt 0 ]; then
    count=$((n / PULLED_EVERY))
    [ "$count" -le "$PULLED_MAX" ] || count="$PULLED_MAX"
    while [ "$i" -lt "$count" ]; do
      printf 'Pulled 1 Successfully pulled image "x%s" in 1s (1s including waiting). Image size: 1 bytes.\n' "$i"
      i=$((i + 1))
    done
  fi
  if [ "$CRASHLOOP" -eq 1 ]; then
    printf 'Pulled %s Container image "x" already present on machine\n' "$n"
    printf 'Started %s Started container x\n' "$n"
  fi
}
kube() {
  local verb
  for verb in "$@"; do
    case "$verb" in
      rollout)
        add_poll
        if [ "$ROLLOUT_AFTER" -gt 0 ] && [ "$(polls)" -ge "$ROLLOUT_AFTER" ]; then
          return 0
        fi
        printf 'Waiting for deployment "x" rollout to finish\n' >&2
        return 1
        ;;
      pods)
        if [ "$PODS_UNTIL" -eq 0 ] || [ "$(polls)" -le "$PODS_UNTIL" ]; then
          [ -z "$PODS" ] || printf '%s\n' "$PODS"
        fi
        return 0
        ;;
      events)
        events_now
        return 0
        ;;
    esac
  done
  return 1
}
sleep() { :; }
pull_clock() { printf '%s' $(($(polls) * PULL_POLL_SECONDS)); }
pull_bytes() {
  local n
  [ "$BYTES_UNTIL" -gt 0 ] || return 1
  n="$(polls)"
  [ "$n" -le "$BYTES_UNTIL" ] || n="$BYTES_UNTIL"
  printf '%s' $((n * 2097152))
}
die() {
  printf 'wait: %s\n' "$1" >&2
  exit 1
}

# run_case NAME LIMIT [STEP]: runs wait_rollout on a subshell, sets OUTPUT and
# STATUS.
run_case() {
  cases=$((cases + 1))
  : >"$work/polls"
  STATUS=0
  OUTPUT="$(wait_rollout app deployment/x "$2" "${3:-}" 2>&1)" || STATUS=$?
  CASE="$1"
}

expect_status() {
  [ "$STATUS" -eq "$1" ] || {
    fail "$CASE: exit status $STATUS, $1 expected; output: $OUTPUT"
  }
}

expect_text() {
  case "$OUTPUT" in
    *"$1"*) ;;
    *) fail "$CASE: the output does not say: $1 (output: $OUTPUT)" ;;
  esac
}

expect_no_text() {
  case "$OUTPUT" in
    *"$1"*) fail "$CASE: the output says: $1 (output: $OUTPUT)" ;;
  esac
}

expect_polls_at_most() {
  [ "$(polls)" -le "$1" ] || fail "$CASE: $(polls) polls, $1 at most: the wait is not bounded"
}

expect_polls_at_least() {
  [ "$(polls)" -ge "$1" ] || fail "$CASE: $(polls) polls, $1 at least: the wait stopped while the pull still moved"
}

# 1. A rollout that completes at the first look.
ROLLOUT_AFTER=1 PODS="" PODS_UNTIL=0
run_case "rollout complete" 300
expect_status 0
[ -z "$OUTPUT" ] || fail "$CASE: prints \"$OUTPUT\", nothing expected"

# 2. A pull error that lasts: the first start needs the network, the registry
# is named.
ROLLOUT_AFTER=0 PODS="ImagePullBackOff docker.io/envoyproxy/gateway:v1.10.0@sha256:c2243d43518bed91d3ed8c2db849a4b7a14ac9b96eb019f2ab104bb1ca8572b1" PODS_UNTIL=0
run_case "pull error that lasts" 300
expect_status 1
expect_text "docker.io"
expect_text "envoyproxy/gateway:v1.10.0"
expect_text "the first start needs the network"
expect_text "task up"
expect_polls_at_most $((PULL_ERROR_SECONDS / PULL_POLL_SECONDS + 3))

# 3. An image with no registry in its name comes from docker.io.
ROLLOUT_AFTER=0 PODS="ErrImagePull postgres:18.7-trixie" PODS_UNTIL=0
run_case "image without a registry" 300
expect_status 1
expect_text "docker.io"

# 4. Another registry is named as it is written, port included.
ROLLOUT_AFTER=0 PODS="ErrImagePull ghcr.io:443/fluxcd/source-controller:v1" PODS_UNTIL=0
run_case "registry with a port" 300
expect_status 1
expect_text "ghcr.io:443"

# 5. A pull error that clears before the delay does not stop the wait.
ROLLOUT_AFTER=6 PODS="ErrImagePull docker.io/library/postgres:18.7-trixie" PODS_UNTIL=3
run_case "pull error that clears" 300
expect_status 0

# 6. A container that waits for its image and receives nothing: the wait stops
# after PULL_STALL_SECONDS, and the message names the step, the image and the
# registry (E17-1).
ROLLOUT_AFTER=0 PODS="ContainerCreating ghcr.io/fluxcd/source-controller:v1.9.0" PODS_UNTIL=0
run_case "pull that never starts" 60 flux
expect_status 1
expect_text "flux"
expect_text "ghcr.io/fluxcd/source-controller:v1.9.0"
expect_text "the registry ghcr.io"
expect_text "no progress"
expect_text "slow or limits pulls"
expect_polls_at_least $((PULL_STALL_SECONDS / PULL_POLL_SECONDS))
expect_polls_at_most $((PULL_STALL_SECONDS / PULL_POLL_SECONDS + 3))

# 7. A rollout that fails for another reason: returns 1, names no registry,
# and keeps the limit of its caller.
ROLLOUT_AFTER=0 PODS="" PODS_UNTIL=0
run_case "other failure up to the limit" 60
expect_status 1
expect_no_text "registry"
expect_polls_at_most $((60 / PULL_POLL_SECONDS + 3))

# 8. A slow pull that progresses: bytes arrive for 1000 s, far beyond the
# limit of the caller, and the rollout completes. Nothing stops it, and the
# output says that the pull is going on.
ROLLOUT_AFTER=200 PODS="ContainerCreating docker.io/library/postgres:18.7-trixie" PODS_UNTIL=0 BYTES_UNTIL=$FOREVER
run_case "slow pull that progresses" 60 database
expect_status 0
expect_text "still pulling"
expect_text "docker.io/library/postgres:18.7-trixie"

# 9. A pull that moves, then stalls: it ran 50 s, then received nothing. The
# wait lasts PULL_STALL_SECONDS after the last byte, not the limit of the
# caller, then stops naming the registry.
ROLLOUT_AFTER=0 PODS="ContainerCreating ghcr.io/fluxcd/kustomize-controller:v1.9.0" PODS_UNTIL=0 BYTES_UNTIL=10
run_case "pull that stalls after 50 s" 60 flux
expect_status 1
expect_text "ghcr.io"
expect_text "no progress"
expect_polls_at_least $((10 + PULL_STALL_SECONDS / PULL_POLL_SECONDS))
expect_polls_at_most $((10 + PULL_STALL_SECONDS / PULL_POLL_SECONDS + 3))

# 10. No byte counter (no engine to ask): a pull that completes is progress
# too. A pull completes every 200 s, the rollout ends at 1100 s.
ROLLOUT_AFTER=220 PODS="ContainerCreating quay.io/keycloak/keycloak:26.0" PODS_UNTIL=0 BYTES_UNTIL=0 PULLED_EVERY=40
run_case "completed pulls are progress" 60 identity
expect_status 0
PULLED_EVERY=0

# 11. The ceiling: bytes arrive for ever, and the wait still ends at
# PULL_CEILING_SECONDS, saying so.
ROLLOUT_AFTER=0 PODS="ContainerCreating docker.io/library/postgres:18.7-trixie" PODS_UNTIL=0 BYTES_UNTIL=$FOREVER
run_case "ceiling" 60 database
expect_status 1
expect_text "ceiling"
expect_text "database"
expect_text "docker.io/library/postgres:18.7-trixie"
expect_polls_at_least $((PULL_CEILING_SECONDS / PULL_POLL_SECONDS))
expect_polls_at_most $((PULL_CEILING_SECONDS / PULL_POLL_SECONDS + 3))

# 12. A container that restarts with its image on the machine is no progress:
# the events say "already present", and the wait keeps the limit of its caller.
ROLLOUT_AFTER=0 PODS="" PODS_UNTIL=0 BYTES_UNTIL=0 CRASHLOOP=1
run_case "restarts of a container are no progress" 60
CRASHLOOP=0
expect_status 1
expect_polls_at_most $((60 / PULL_POLL_SECONDS + 3))

# 13. A pull error that lasts while bytes keep arriving (a slow link, the
# mirror still fetching) does not stop the task; once the bytes stop, the
# delay of a pull error starts.
ROLLOUT_AFTER=0 PODS="ImagePullBackOff docker.io/library/postgres:18.7-trixie" PODS_UNTIL=0 BYTES_UNTIL=40
run_case "pull error while bytes arrive" 300 database
expect_status 1
expect_text "the first start needs the network"
expect_polls_at_least $((40 + PULL_ERROR_SECONDS / PULL_POLL_SECONDS - 1))
expect_polls_at_most $((40 + PULL_ERROR_SECONDS / PULL_POLL_SECONDS + 3))

# 14. The wait of a poll that is not a rollout (pull_extends): no container
# waits for an image, so it gives no patience.
extends_case() {
  cases=$((cases + 1))
  CASE="$1"
  : >"$work/polls"
  # shellcheck disable=SC2034 # read by the library
  PULL_FIRST=""
  pull_watch_reset
  EXTENDS=0
  while pull_extends app; do
    add_poll
    EXTENDS=$((EXTENDS + 1))
    [ "$EXTENDS" -lt 2000 ] || break
  done
}
ROLLOUT_AFTER=0 PODS="" PODS_UNTIL=0 BYTES_UNTIL=$FOREVER
extends_case "pull_extends, no container waits for an image"
[ "$EXTENDS" -eq 0 ] || fail "$CASE: gives patience $EXTENDS times with no container that waits for an image"

# 15. pull_extends, a proxy that pulls: patient while the bytes arrive (20
# polls), then PULL_STALL_SECONDS after the last of them.
ROLLOUT_AFTER=0 PODS="ContainerCreating docker.io/envoyproxy/envoy:v1.38.0" PODS_UNTIL=0 BYTES_UNTIL=20
extends_case "pull_extends, a pull that stalls"
[ "$EXTENDS" -ge $((20 + PULL_STALL_SECONDS / PULL_POLL_SECONDS - 1)) ] ||
  fail "$CASE: gives up after $EXTENDS polls, while the pull still moved"
[ "$EXTENDS" -le $((20 + PULL_STALL_SECONDS / PULL_POLL_SECONDS + 3)) ] ||
  fail "$CASE: still patient after $EXTENDS polls: the stall is not detected"
[ "$PULL_STOP_REASON" = stall ] || fail "$CASE: the reason of the stop is \"$PULL_STOP_REASON\", stall expected"
cases=$((cases + 1))
CASE="pull_stalled names the step, the image and the registry"
STATUS=0
OUTPUT="$(pull_stalled app ready 2>&1)" || STATUS=$?
expect_status 1
expect_text "ready"
expect_text "docker.io/envoyproxy/envoy:v1.38.0"
expect_text "the registry docker.io"
expect_text "no progress"

# 16. pull_extends, the ceiling.
ROLLOUT_AFTER=0 PODS="ContainerCreating docker.io/envoyproxy/envoy:v1.38.0" PODS_UNTIL=0 BYTES_UNTIL=$FOREVER
extends_case "pull_extends, the ceiling"
[ "$PULL_STOP_REASON" = ceiling ] || fail "$CASE: the reason of the stop is \"$PULL_STOP_REASON\", ceiling expected"
[ "$EXTENDS" -le $((PULL_CEILING_SECONDS / PULL_POLL_SECONDS + 3)) ] ||
  fail "$CASE: still patient after $EXTENDS polls, past the ceiling"

# 17. The byte counter: the bytes received by the node and by the mirror, read
# from docker stats, in the units that docker prints (docs.docker.com, "docker
# container stats", read on 2026-12-01: "916B / 0B", "2.48kB / 0B", and a
# space before the unit on Windows). The other containers are left out.
cases=$((cases + 1))
CASE="byte counter"
total="$(
  eval "$real_pull_bytes"
  # shellcheck disable=SC2329 # called by pull_bytes
  docker() {
    printf '%s\n' "$CLUSTER_NAME-mirror 1.5MB / 2MB" "$CLUSTER_NAME-control-plane 2.5 kB / 1MB" "other-container 9GB / 1MB"
  }
  pull_bytes
)"
[ "$total" = 1502500 ] || fail "$CASE: counts \"$total\" bytes, 1502500 expected (1.5MB of the mirror and 2.5 kB of the node)"

# 18. The waits of the scripts: each rollout wait of platform.sh, flux.sh,
# app.sh, identity.sh and cache.sh goes through wait_rollout, with the name of
# its step, and none calls kubectl rollout status on its own.
for script in platform.sh flux.sh app.sh identity.sh cache.sh; do
  cases=$((cases + 1))
  if grep -n -E '(^|[^_a-z])kube(_ns)?( .*)? rollout status' "$root/local/scripts/$script" >/dev/null; then
    fail "local/scripts/$script calls kubectl rollout status itself: use wait_rollout of lib/pull-wait.sh (T127)"
  fi
  if ! grep -q 'pull-wait.sh' "$root/local/scripts/$script"; then
    fail "local/scripts/$script does not source lib/pull-wait.sh (T127)"
  fi
  if grep -E 'wait_rollout "' "$root/local/scripts/$script" | grep -v -E '_SECONDS" [a-z-]+( |;|$)' >/dev/null; then
    fail "local/scripts/$script calls wait_rollout without the name of its step as the fourth argument (E17-1)"
  fi
done

if [ "$failures" -gt 0 ]; then
  printf '%s failure(s) in %s case(s).\n' "$failures" "$cases"
  exit 1
fi
printf 'passed, %s cases.\n' "$cases"
