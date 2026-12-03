#!/usr/bin/env bash
# The short start of a render on kind (spec 003, T010; FR-002, FR-015;
# research RS-01), run by the jobs matrix-boot (<combination>) of
# .github/workflows/blueprint-matrix.yml on a render of the celian CLI. It
# proves that the single start command of the render works, and nothing more:
# the tests on kind of the golden repo stay in golden-saas-b2b.yml.
#
# Steps, each named in the message of a failure, with the combination:
# - render: the folder holds the files of a render with the local target;
# - guard: the guard of the render (local/tests/e2e/lib/guard.sh) refuses a
#   cluster, a mirror container or a mirror volume of the same names, which a
#   task down would remove; nothing is started then;
# - up: task up in the render, without PROFILE: the render chooses its own
#   profile, as on the PC of a user (D23, research RS-02);
# - pods: every pod of the cluster is ready, or has completed;
# - healthz: GET /api/healthz answers 200 through the gateway, on the port of
#   local/tasks/local.yml and under the Host of the routes, as app.sh asks it;
# - down: task down, whenever task up ran, even after a failure.
# When task up fails, the pods that are not ready are listed too: task up names
# the Deployments it waits for, not the other pods.
#
# task up runs under a HOME of its own, so that the kubeconfig of the project
# never touches the ~/.kube of the caller; DOCKER_CONFIG keeps the
# configuration of the docker CLI, as local/tests/e2e/run.sh does. The names of
# the cluster and of its kubeconfig come from local/scripts/lib/local-env.sh of
# the render.
#
# Usage: scripts/ci/boot-render.sh <render> <combination>
# Exit: 0 when every step passed; 1 when a step failed; 2 on a wrong call or a
# folder that is not a render, before anything is started.
# BOOT_PODS_SECONDS, BOOT_PAUSE_SECONDS and BOOT_HEALTHZ_TRIES shorten the waits
# for tests/ci/boot-render-test.sh.
set -uo pipefail

readonly RENDER_FILES=(
  celian.lock.yaml
  .copier-answers.yml
  Taskfile.yml
  local/tasks/local.yml
  local/scripts/lib/local-env.sh
  local/tests/e2e/lib/guard.sh
)
readonly TOOLS=(task kubectl kind docker curl)
readonly HEALTHZ_PATH="/api/healthz"
# The Host that the routes of the gateway answer, the one of local/scripts/app.sh.
readonly GATEWAY_HOST="localhost"
readonly CURL_MAX_SECONDS=10
# One pod per line: <namespace>/<name> <phase> <status of the Ready condition>
# (https://kubernetes.io/docs/reference/kubectl/jsonpath/, read on 2026-12-03).
readonly POD_JSONPATH='{range .items[*]}{.metadata.namespace}{"/"}{.metadata.name}{" "}{.status.phase}{" "}{.status.conditions[?(@.type=="Ready")].status}{"\n"}{end}'

pods_seconds="${BOOT_PODS_SECONDS:-300}"
pause_seconds="${BOOT_PAUSE_SECONDS:-5}"
healthz_tries="${BOOT_HEALTHZ_TRIES:-6}"

combination="${2:-}"

# say TEXT: progress, on stdout.
say() {
  printf 'boot-render: %s: %s\n' "$combination" "$1"
}

# fail_step STEP TEXT: a failure of STEP, on stderr.
fail_step() {
  printf 'boot-render: %s: %s: %s\n' "$combination" "$1" "$2" >&2
}

if [ "$#" -ne 2 ]; then
  echo "usage: scripts/ci/boot-render.sh <render> <combination>" >&2
  exit 2
fi
render="$1"
if [[ ! $combination =~ ^[a-z0-9]+(-[a-z0-9]+)*$ ]]; then
  echo "boot-render: the combination '$combination' is not a name such as local-lite." >&2
  exit 2
fi
for name in "$pods_seconds" "$pause_seconds" "$healthz_tries"; do
  [[ $name =~ ^[0-9]+$ ]] || {
    echo "boot-render: BOOT_PODS_SECONDS, BOOT_PAUSE_SECONDS and BOOT_HEALTHZ_TRIES take whole numbers." >&2
    exit 2
  }
done

# --- render ------------------------------------------------------------------------

if [ ! -d "$render" ]; then
  fail_step render "$render is not a folder. Nothing was started."
  exit 2
fi
render="$(CDPATH='' cd -- "$render" && pwd)"
for file in "${RENDER_FILES[@]}"; do
  if [ ! -f "$render/$file" ]; then
    fail_step render "$render is not a render of the celian CLI with the local target: $file is missing. Nothing was started."
    exit 2
  fi
done
port="$(sed -n -E 's/^  GATEWAY_HTTP_PORT: "([0-9]+)"$/\1/p' "$render/local/tasks/local.yml")"
if [[ ! $port =~ ^[0-9]+$ ]]; then
  fail_step render "local/tasks/local.yml sets no GATEWAY_HTTP_PORT: the port of the gateway is unknown. Nothing was started."
  exit 2
fi
for tool in "${TOOLS[@]}"; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    fail_step render "$tool is not on PATH. Nothing was started."
    exit 2
  fi
done

# The render chooses its profile, and the kubeconfig is the one of the project.
unset PROFILE KUBECONFIG

# --- guard -------------------------------------------------------------------------

# shellcheck source=/dev/null # the guard of the render, checked in the render
. "$render/local/tests/e2e/lib/guard.sh"
if ! e2e_guard; then
  fail_step guard "the environment of the project already exists, or the engine does not answer (see above). Nothing was started or removed."
  exit 1
fi

work="$(mktemp -d)" || exit 2
up_started=no

# on_exit: task down whenever task up ran, then the folder of the HOME. A task
# down that fails turns a pass into a failure.
# shellcheck disable=SC2329 # run by the trap below
on_exit() {
  local code=$?
  trap - EXIT
  if [ "$up_started" = yes ]; then
    say "task down"
    if ! (CDPATH='' cd -- "$render" && task down); then
      fail_step down "task down failed: check kind get clusters and docker ps."
      [ "$code" -ne 0 ] || code=1
    fi
  fi
  rm -rf "${work:?}"
  exit "$code"
}
trap on_exit EXIT

export DOCKER_CONFIG="${DOCKER_CONFIG:-${HOME:?}/.docker}"
export HOME="$work/home"
mkdir -p "$HOME"
# CLUSTER_NAME, KUBE_CONTEXT, KUBECONFIG_FILE and kube(), under the new HOME.
# shellcheck source=/dev/null # the names of the render, checked in the render
. "$render/local/scripts/lib/local-env.sh"

# unready_pods: the pods that are neither ready nor completed, one per line,
# from the lines of POD_JSONPATH on stdin.
unready_pods() {
  awk 'NF > 0 && $2 != "Succeeded" && $3 != "True" {
    ready = ($3 == "") ? "none" : $3
    printf "%s is not ready (phase %s, Ready %s)\n", $1, $2, ready
  }'
}

# report_pods STEP: names each pod that is not ready, after a failure of STEP.
report_pods() {
  local pods line
  if ! pods="$(kube get pods --all-namespaces --output "jsonpath=$POD_JSONPATH" 2>&1)"; then
    fail_step "$1" "the pods could not be read: $pods"
    return 0
  fi
  while IFS= read -r line; do
    [ -z "$line" ] || fail_step "$1" "$line"
  done < <(unready_pods <<<"$pods")
}

# --- up ----------------------------------------------------------------------------

start="$SECONDS"
say "task up in $render, the profile chosen by the render"
up_started=yes
(CDPATH='' cd -- "$render" && task up)
up_code=$?
if [ "$up_code" -ne 0 ]; then
  fail_step up "task up failed with exit code $up_code after $((SECONDS - start)) s."
  report_pods up
  exit 1
fi

# --- pods --------------------------------------------------------------------------

deadline=$((SECONDS + pods_seconds))
while :; do
  problem=""
  if pods="$(kube get pods --all-namespaces --output "jsonpath=$POD_JSONPATH" 2>&1)"; then
    if [ -z "$(tr -d '[:space:]' <<<"$pods")" ]; then
      problem="no pod at all in the cluster"
    elif [ -z "$(unready_pods <<<"$pods")" ]; then
      break
    else
      problem="unready"
    fi
  else
    problem="the pods could not be read: $pods"
  fi
  if [ "$SECONDS" -ge "$deadline" ]; then
    if [ "$problem" = unready ]; then
      while IFS= read -r line; do
        fail_step pods "$line after $pods_seconds s"
      done < <(unready_pods <<<"$pods")
    else
      fail_step pods "$problem after $pods_seconds s"
    fi
    exit 1
  fi
  sleep "$pause_seconds"
done
say "every pod is ready or completed"

# --- healthz -----------------------------------------------------------------------

url="http://127.0.0.1:$port$HEALTHZ_PATH"
try=1
while :; do
  curl_code=0
  http_status="$(curl --silent --show-error --output /dev/null --write-out '%{http_code}' \
    --max-time "$CURL_MAX_SECONDS" --header "Host: $GATEWAY_HOST" "$url" 2>"$work/curl.err")" ||
    curl_code=$?
  [ "$curl_code" -eq 0 ] && [ "$http_status" = 200 ] && break
  if [ "$try" -ge "$healthz_tries" ]; then
    if [ "$curl_code" -ne 0 ]; then
      fail_step healthz "GET $HEALTHZ_PATH through the gateway on 127.0.0.1:$port got no HTTP answer (curl exit $curl_code: $(tr '\n' ' ' <"$work/curl.err")), 200 expected."
    else
      fail_step healthz "GET $HEALTHZ_PATH through the gateway on 127.0.0.1:$port answered $http_status, 200 expected."
    fi
    report_pods healthz
    exit 1
  fi
  try=$((try + 1))
  sleep "$pause_seconds"
done

say "started in $((SECONDS - start)) s: every pod ready, GET $HEALTHZ_PATH answered 200 through the gateway on 127.0.0.1:$port."
exit 0
