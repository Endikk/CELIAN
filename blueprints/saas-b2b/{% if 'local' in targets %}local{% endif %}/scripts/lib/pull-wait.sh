# shellcheck shell=bash
# The wait for a rollout whose pods pull an image (spec 001, T127 and E17-1;
# contracts/task-cli.md: "Registre public lent ou qui limite", "Premier
# démarrage sans réseau"). Sourced by local/scripts/platform.sh, flux.sh,
# app.sh, identity.sh and cache.sh, after lib/local-env.sh. The caller defines
# die (its own prefix) and kube (the kubectl of the project).
#
# Every wait of task up on a pod goes through wait_rollout, with the name of
# its step, so that none ends on a bare timeout of kubectl:
# - it polls the rollout every PULL_POLL_SECONDS;
# - a pull error (ErrImagePull, ImagePullBackOff) that lasts
#   PULL_ERROR_SECONDS stops the task at once, and the message names the step,
#   the image, its registry, and says that the first start needs the network:
#   the mirror holds only what an earlier task up pulled (ADR-011), so a first
#   start without the registry, or with one that refuses the pulls, ends here;
# - a pull error that clears within that delay is a retry of the kubelet, not
#   a failure; one that lasts while bytes keep arriving is not a block either
#   (a slow link, the mirror still fetching), and its delay starts again from
#   the last bytes;
# - while a container waits for its image, the wait does not end on the limit
#   of its caller: it follows the pull. Progress is bytes received by the node
#   and the mirror (pull_bytes: PULL_PROGRESS_BYTES between two looks) or a pull
#   that completes (an event Pulled, "Successfully pulled image"). The wait
#   ends after PULL_STALL_SECONDS without progress, which is a real block, and
#   at the latest PULL_CEILING_SECONDS after the first wait of the script, the
#   ceiling of the pulls of one step. Either way the message names the step,
#   the image and the registry, and says that the mirror keeps what it received;
# - a wait where no container waits for an image keeps the limit its caller
#   gives, counted from the last progress; the restart of a container whose
#   image is already on the machine is no progress.
#
# pull_extends gives the same patience to a wait that polls something else than
# a rollout (the gateway, which answers once its proxy has pulled its image).
#
# The pull wait costs nothing on a start that works: the first poll returns
# when the rollout is complete, before any other call.

# How often the rollout is looked at, and how long a pull error must last
# before it stops the task. The kubelet retries a failed pull with a growing
# delay (ImagePullBackOff, five minutes at most): 60 s covers the first
# retries of a slow registry, and an unreachable one fails from the first try.
readonly PULL_POLL_SECONDS=5
readonly PULL_ERROR_SECONDS=60
# The pause between two polls when kubectl answered at once (a rollout not
# created yet): a poll that waits has no need of it.
readonly PULL_PAUSE_SECONDS=1
# How long a pull may go without progress before it counts as blocked: five
# minutes, the limit that the steps had as a fixed delay. The relevé of
# 2026-12-01 saw 2.7 to 6.1 Mbit/s, where a megabyte arrives in 3 s at worst.
readonly PULL_STALL_SECONDS=300
# The ceiling of the pull waits of one step, one hour from the first of them:
# at 2.7 Mbit/s the 840 MB of the standard profile take 41 minutes, and each
# step of task up is its own process. A connection slower than that does not
# start in one task up; run it again, the mirror keeps what it received.
readonly PULL_CEILING_SECONDS=3600
# The bytes that count as progress between two looks, cumulated since the last
# progress: 1 MiB. docker stats prints three significant digits, so the counter
# of a node that received a gigabyte moves by 10 MB at a time; and the calls of
# kubectl that task up makes add a few kilobytes at each poll, which this
# threshold keeps from passing for a pull.
readonly PULL_PROGRESS_BYTES=1048576
# How often a wait that is going on says so.
readonly PULL_REPORT_SECONDS=60

# The watch: the clock of the first wait of the script (origin of the ceiling),
# of the last progress, the counters at the last progress, whether the last
# look saw bytes, and why the last wait ended (stall or ceiling).
# shellcheck disable=SC2034 # PULL_BYTES_GREW and PULL_STOP_REASON are read by the callers
{
  PULL_FIRST=""
  PULL_LAST=0
  PULL_BYTES_MARK=""
  PULL_PULLED_MARK=""
  PULL_BYTES_GREW=0
  PULL_STOP_REASON=""
  PULL_REPORTED=0
}

# pull_clock: seconds, from any origin. A test replaces it.
pull_clock() {
  printf '%s' "$SECONDS"
}

# registry_of IMAGE: the registry host of an image reference, as Kubernetes
# reads it: the first part when it holds a dot or a colon or is localhost,
# docker.io otherwise.
registry_of() {
  local first="${1%%/*}"
  case "$1" in
    */*)
      case "$first" in
        *.* | *:* | localhost) printf '%s' "$first" ;;
        *) printf 'docker.io' ;;
      esac
      ;;
    *) printf 'docker.io' ;;
  esac
}

# container_states NAMESPACE: one line "<reason> <image>" per container of a
# pod of the namespace that waits, the reason of the wait first. A running
# container gives no line.
container_states() {
  kube --namespace "$1" get pods --output \
    'jsonpath={range .items[*]}{range .status.initContainerStatuses[*]}{.state.waiting.reason}{" "}{.image}{"\n"}{end}{range .status.containerStatuses[*]}{.state.waiting.reason}{" "}{.image}{"\n"}{end}{end}' 2>/dev/null |
    awk 'NF == 2 { print }'
}

# pull_errors NAMESPACE: the "<reason> <image>" lines of the containers whose
# pull fails.
pull_errors() {
  container_states "$1" | awk '$1 == "ErrImagePull" || $1 == "ImagePullBackOff" { print }'
}

# waiting_images NAMESPACE: the lines of the containers still waiting for their
# image or their creation, pull errors included.
waiting_images() {
  container_states "$1" |
    awk '$1 == "ContainerCreating" || $1 == "PodInitializing" || $1 == "ErrImagePull" || $1 == "ImagePullBackOff" { print }'
}

# pull_bytes: the bytes received, in all, by the node of the cluster and the
# mirror, as docker stats gives them (a node that pulls through the mirror
# counts them twice, which only makes the signal clearer; one that goes round
# the mirror counts them once). Fails, printing nothing, when the engine
# does not answer. docker prints "<received> / <sent>" with the units B, kB,
# MB, GB and TB, a space before the unit on some platforms (docs.docker.com,
# "docker container stats", read on 2026-12-01).
pull_bytes() {
  docker stats --no-stream --format '{{.Name}} {{.NetIO}}' 2>/dev/null |
    awk -v node="$NODE_CONTAINER" -v mirror="$MIRROR_CONTAINER" '
      BEGIN {
        scale["B"] = 1; scale["kB"] = 1000; scale["KB"] = 1000; scale["MB"] = 1000000
        scale["GB"] = 1000000000; scale["TB"] = 1000000000000
        scale["KiB"] = 1024; scale["MiB"] = 1048576; scale["GiB"] = 1073741824; scale["TiB"] = 1099511627776
      }
      $1 == node || $1 == mirror {
        rest = substr($0, length($1) + 2)
        split(rest, parts, " / ")
        received = parts[1]
        if (match(received, /^[0-9.]+/) == 0) next
        number = substr(received, 1, RLENGTH) + 0
        unit = substr(received, RLENGTH + 1)
        sub(/^ +/, "", unit)
        if (!(unit in scale)) next
        total += number * scale[unit]
        seen = 1
      }
      END { if (seen) printf "%.0f", total; else exit 1 }'
}

# pull_completed: how many pulls the kubelets of the cluster report completed.
# The event of a container that restarts with its image on the machine has
# the reason Pulled too ("already present on machine"): it is left out, or a
# container in a restart loop would look like a pull that goes on
# (kubernetes/pkg/kubelet/images/image_manager.go, read on 2026-12-01).
pull_completed() {
  kube get events --all-namespaces --output \
    'jsonpath={range .items[*]}{.reason}{" "}{.count}{" "}{.message}{"\n"}{end}' 2>/dev/null |
    awk '$1 == "Pulled" && /Successfully pulled/ { n++ } END { print n + 0 }'
}

# pull_watch_reset: starts a watch. The origin of the ceiling stays that of the
# first watch of the script.
pull_watch_reset() {
  local now
  now="$(pull_clock)"
  if [ -z "$PULL_FIRST" ]; then
    PULL_FIRST="$now"
  fi
  PULL_LAST="$now"
  PULL_REPORTED="$now"
  PULL_BYTES_MARK=""
  PULL_PULLED_MARK=""
  PULL_BYTES_GREW=0
  PULL_STOP_REASON=""
}

# pull_progress_poll: looks at the byte counter and at the completed pulls, and
# notes the time of any progress. The first look of a watch only takes the
# counters as they are. A counter that goes down (a container started again)
# takes the new value.
pull_progress_poll() {
  local now bytes pulled
  now="$(pull_clock)"
  PULL_BYTES_GREW=0
  bytes="$(pull_bytes)" || bytes=""
  if [[ $bytes =~ ^[0-9]+$ ]]; then
    if [ -z "$PULL_BYTES_MARK" ] || [ "$bytes" -lt "$PULL_BYTES_MARK" ]; then
      PULL_BYTES_MARK="$bytes"
    elif [ $((bytes - PULL_BYTES_MARK)) -ge "$PULL_PROGRESS_BYTES" ]; then
      PULL_BYTES_MARK="$bytes"
      PULL_BYTES_GREW=1
      PULL_LAST="$now"
    fi
  fi
  pulled="$(pull_completed)" || pulled=""
  if [[ $pulled =~ ^[0-9]+$ ]]; then
    if [ -z "$PULL_PULLED_MARK" ] || [ "$pulled" -lt "$PULL_PULLED_MARK" ]; then
      PULL_PULLED_MARK="$pulled"
    elif [ "$pulled" -gt "$PULL_PULLED_MARK" ]; then
      PULL_PULLED_MARK="$pulled"
      PULL_LAST="$now"
    fi
  fi
}

# pull_failure SECONDS LINE [STEP]: stops the task with the message of a pull
# that fails: step, image, registry, the first start, what to do.
pull_failure() {
  local seconds="$1" line="$2" step="${3:-}" reason image registry
  reason="${line%% *}"
  image="${line#* }"
  registry="$(registry_of "$image")"
  die "${step:+step $step: }the image $image cannot be pulled from the registry $registry ($reason for $seconds s). The mirror holds only what an earlier task up pulled, so the first start needs the network: check the network and whether $registry limits pulls, then run task up again."
}

# pull_stop_text STEP LINE: why a wait on a pull ended, from PULL_STOP_REASON:
# the step, the image, the registry, and what to do. LINE is "<reason> <image>".
pull_stop_text() {
  local step="$1" image="${2#* }" registry idle
  registry="$(registry_of "$image")"
  idle=$(($(pull_clock) - PULL_LAST))
  if [ "$PULL_STOP_REASON" = ceiling ]; then
    printf 'Step %s: a container still waits for %s, from the registry %s, after the ceiling of %s s for the pulls of one step: the connection is too slow for this step in one run. The mirror keeps what it received: run task up again.' \
      "$step" "$image" "$registry" "$PULL_CEILING_SECONDS"
  else
    printf 'Step %s: no progress for %s s while a container waits for %s, from the registry %s: the registry may be slow or limits pulls. The mirror keeps what it received: run task up again.' \
      "$step" "$idle" "$image" "$registry"
  fi
}

# pull_report STEP LINE: says that a wait goes on, once every
# PULL_REPORT_SECONDS.
pull_report() {
  local now image
  now="$(pull_clock)"
  if [ $((now - PULL_REPORTED)) -lt "$PULL_REPORT_SECONDS" ]; then
    return 0
  fi
  PULL_REPORTED="$now"
  image="${2#* }"
  printf 'Step %s: still pulling %s from the registry %s, %s s since the last progress.\n' \
    "$1" "$image" "$(registry_of "$image")" "$((now - PULL_LAST))" >&2
}

# wait_rollout NAMESPACE TARGET LIMIT STEP: waits until TARGET (deployment/x or
# statefulset/y) of NAMESPACE is rolled out. LIMIT is how long a rollout may go
# without progress when no container waits for an image; STEP names the step
# of task up in the messages. Returns 0 when the rollout is complete, 1 when
# the wait ended on the limit, a stall or the ceiling, after naming on stderr
# the image and the registry that a container still waits for; stops the task
# through die on a pull error that lasts.
wait_rollout() {
  local namespace="$1" target="$2" limit="$3" step="${4:-wait}" now since=-1 errors last="" waiting window
  pull_watch_reset
  while :; do
    if last="$(kube --namespace "$namespace" rollout status "$target" --timeout="${PULL_POLL_SECONDS}s" 2>&1)"; then
      return 0
    fi
    now="$(pull_clock)"
    pull_progress_poll
    errors="$(pull_errors "$namespace")"
    if [ -z "$errors" ] || [ "$PULL_BYTES_GREW" -eq 1 ]; then
      since=-1
    else
      [ "$since" -ge 0 ] || since="$now"
      if [ $((now - since)) -ge "$PULL_ERROR_SECONDS" ]; then
        pull_failure $((now - since)) "$(printf '%s\n' "$errors" | head -n 1)" "$step"
      fi
    fi
    waiting="$(waiting_images "$namespace" | head -n 1)"
    window="$limit"
    if [ -n "$waiting" ] && [ "$window" -lt "$PULL_STALL_SECONDS" ]; then
      window="$PULL_STALL_SECONDS"
    fi
    if [ $((now - PULL_FIRST)) -ge "$PULL_CEILING_SECONDS" ]; then
      PULL_STOP_REASON=ceiling
      break
    fi
    if [ $((now - PULL_LAST)) -ge "$window" ]; then
      PULL_STOP_REASON=stall
      break
    fi
    if [ -n "$waiting" ]; then
      pull_report "$step" "$waiting"
    fi
    sleep "$PULL_PAUSE_SECONDS"
  done
  [ -z "$last" ] || printf '%s\n' "$last" >&2
  if [ -n "$waiting" ]; then
    printf '%s\n' "$(pull_stop_text "$step" "$waiting")" >&2
  fi
  return 1
}

# pull_extends NAMESPACE: for a wait that polls something else than a rollout
# and whose own limit has come: succeeds, and the caller waits on, while a
# container of NAMESPACE waits for its image and the pull progresses. Fails when
# none waits, or on a stall or the ceiling (PULL_STOP_REASON says which). Call
# pull_watch_reset before the wait.
pull_extends() {
  local now waiting
  now="$(pull_clock)"
  pull_progress_poll
  PULL_STOP_REASON=""
  waiting="$(waiting_images "$1" | head -n 1)"
  if [ -z "$waiting" ]; then
    return 1
  fi
  if [ $((now - PULL_FIRST)) -ge "$PULL_CEILING_SECONDS" ]; then
    PULL_STOP_REASON=ceiling
    return 1
  fi
  if [ $((now - PULL_LAST)) -ge "$PULL_STALL_SECONDS" ]; then
    PULL_STOP_REASON=stall
    return 1
  fi
  return 0
}

# pull_stalled NAMESPACE STEP: after pull_extends failed, stops the task with
# the message of a stalled pull if a container of NAMESPACE still waits for its
# image; fails, saying nothing, when none does.
pull_stalled() {
  local line
  line="$(waiting_images "$1" | head -n 1)"
  if [ -z "$line" ]; then
    return 1
  fi
  die "$(pull_stop_text "$2" "$line")"
}
