#!/usr/bin/env bash
# Tests of scripts/ci/boot-render.sh, the short start of a render on kind
# (spec 003, T009; FR-002, FR-015; research RS-01), with no cluster, no network
# and no container engine. Stand-ins for task, kubectl, curl, kind and docker
# (tests/ci/fakes/boot/) come first on PATH, and the render is a folder that
# holds the few files of the golden repo that the script reads, plus the two
# files that celian generate writes. The script must:
# - refuse a folder that is not a render, before any call;
# - refuse to start over a cluster of the same name (the guard of the render);
# - run task up in the render without PROFILE, under a HOME of its own;
# - check that every pod is ready, then that /api/healthz answers 200 through
#   the gateway, on the port of local/tasks/local.yml;
# - on a failure, name the combination, the step (up, pods, healthz) and the
#   pod or the route;
# - run task down whenever task up ran, and say when task down fails.
#
# Usage: bash tests/ci/boot-render-test.sh
set -euo pipefail

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(CDPATH='' cd -- "$here/../.." && pwd)"
script="$root/scripts/ci/boot-render.sh"
golden="$root/golden/saas-b2b"
fakes="$here/fakes/boot"

failures=0
fail() {
  failures=$((failures + 1))
  printf 'FAIL: %s\n' "$1"
}

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

if [ ! -f "$script" ]; then
  fail "scripts/ci/boot-render.sh is missing"
  printf '%s failure(s).\n' "$failures"
  exit 1
fi

# make_render DIR: the files of a render of the local target that the script
# reads, taken from the golden repo, its own render.
make_render() {
  local dir="$1" file
  for file in Taskfile.yml local/tasks/local.yml local/scripts/lib/local-env.sh \
    local/tests/e2e/lib/guard.sh; do
    mkdir -p "$dir/$(dirname "$file")"
    cp "$golden/$file" "$dir/$file"
  done
  printf '_commit: %s\n' 0123456789abcdef0123456789abcdef01234567 >"$dir/.copier-answers.yml"
  printf 'blueprint_sha: %s\n' 0123456789abcdef0123456789abcdef01234567 >"$dir/celian.lock.yaml"
}

render="$work/render"
make_render "$render"
render_real="$(CDPATH='' cd -- "$render" && pwd -P)"

readonly READY_PODS="saas-b2b/api-1 Running True
saas-b2b/front-1 Running True
saas-b2b/postgres-0 Running True
envoy-gateway-system/envoy-1 Running True
kube-system/coredns-1 Running True"

# run_boot NAME [VAR=VALUE...] -- ARG...: runs the script with the stand-ins
# first on PATH, a PROFILE in the environment that it must not pass on, no
# wait between two reads, and the variables given. Sets out, status and log.
out=""
status=0
log=""
run_boot() {
  local name="$1"
  shift
  local -a vars=()
  while [ "$#" -gt 0 ] && [ "$1" != -- ]; do
    vars+=("$1")
    shift
  done
  shift
  log="$work/$name.log"
  : >"$log"
  status=0
  out="$(env PATH="$fakes:$PATH" FAKE_LOG="$log" PROFILE=standard \
    BOOT_PODS_SECONDS=0 BOOT_PAUSE_SECONDS=0 BOOT_HEALTHZ_TRIES=1 \
    FAKE_PODS="$READY_PODS" ${vars[@]+"${vars[@]}"} bash "$script" "$@" 2>&1)" || status=$?
}

# expect_status NAME EXPECTED: EXPECTED is ok (0) or failed (not 0).
expect_status() {
  if [ "$2" = ok ] && [ "$status" -ne 0 ]; then
    fail "$1: exit $status, expected 0. Output: $out"
  elif [ "$2" = failed ] && [ "$status" -eq 0 ]; then
    fail "$1: exit 0, expected a failure. Output: $out"
  fi
}

# expect_out NAME TEXT: the output holds TEXT.
expect_out() {
  grep -q -F -e "$2" <<<"$out" || fail "$1: the output does not say \"$2\". Output: $out"
}

# expect_log NAME TEXT / expect_no_log NAME TEXT: the calls hold TEXT, or not.
expect_log() {
  grep -q -F -e "$2" "$log" || fail "$1: no call with \"$2\". Calls: $(cat "$log")"
}
expect_no_log() {
  if grep -q -F -e "$2" "$log"; then
    fail "$1: a call with \"$2\" was made. Calls: $(cat "$log")"
  fi
}

# --- usage and refusals ------------------------------------------------------------

run_boot no-argument --
expect_status "no argument" failed
expect_no_log "no argument" "task "

run_boot bad-combination -- "$render" "Local Lite"
expect_status "a combination name with a space" failed
expect_no_log "a combination name with a space" "task "

run_boot not-a-folder -- "$work/missing" local-lite
expect_status "a folder that does not exist" failed
expect_out "a folder that does not exist" "local-lite"
expect_no_log "a folder that does not exist" "task "

mkdir -p "$work/empty"
run_boot not-a-render -- "$work/empty" local-lite
expect_status "an empty folder" failed
expect_out "an empty folder" "not a render"
expect_no_log "an empty folder" "task "

make_render "$work/no-lock"
rm "$work/no-lock/celian.lock.yaml"
run_boot no-lock -- "$work/no-lock" local-lite
expect_status "a render without celian.lock.yaml" failed
expect_out "a render without celian.lock.yaml" "celian.lock.yaml"
expect_no_log "a render without celian.lock.yaml" "task "

make_render "$work/no-local"
rm -r "$work/no-local/local"
run_boot no-local -- "$work/no-local" gcp-only
expect_status "a render without the local target" failed
expect_out "a render without the local target" "local/tasks/local.yml"
expect_no_log "a render without the local target" "task "

# The guard of the render: a cluster of the same name exists, nothing starts and
# nothing is removed.
run_boot guard FAKE_KIND_CLUSTERS=saas-b2b -- "$render" local-lite
expect_status "a cluster of the same name exists" failed
expect_out "a cluster of the same name exists" "boot-render: local-lite: guard:"
expect_no_log "a cluster of the same name exists" "task up"
expect_no_log "a cluster of the same name exists" "task down"

# --- a start that passes ------------------------------------------------------------

run_boot pass -- "$render" local-lite
expect_status "every step passes" ok
expect_log "every step passes" "task up PROFILE=<unset>"
expect_log "every step passes" "PWD=$render_real"
expect_log "every step passes" "task down"
expect_log "every step passes" "KUBECONFIG=<unset>"
expect_log "every step passes" "get pods --all-namespaces"
expect_log "every step passes" "--context kind-saas-b2b"
expect_log "every step passes" "/.kube/kind-saas-b2b"
expect_log "every step passes" "http://127.0.0.1:18080/api/healthz"
expect_log "every step passes" "Host: localhost"
expect_out "every step passes" "boot-render: local-lite:"
if [ "$(grep -c -e '^task ' "$log")" -ne 2 ]; then
  fail "every step passes: expected task up then task down, got: $(grep -e '^task ' "$log")"
elif ! grep -e '^task ' "$log" | head -n 1 | grep -q -e '^task up '; then
  fail "every step passes: task down ran before task up"
fi
# The HOME of task up is a folder of its own, removed afterwards; the docker
# configuration stays the one of the caller.
sandbox="$(sed -n -E 's/^task up .* HOME=([^ ]+) .*/\1/p' "$log")"
if [ -z "$sandbox" ] || [ "$sandbox" = "$HOME" ]; then
  fail "every step passes: task up ran under the HOME of the caller ($sandbox)"
elif [ -e "$sandbox" ]; then
  fail "every step passes: the HOME of task up was left behind: $sandbox"
fi
expect_log "every step passes" "DOCKER_CONFIG=${DOCKER_CONFIG:-$HOME/.docker}"

# A pod of a Job that completed is not a pod that failed to start.
run_boot completed FAKE_PODS="$READY_PODS
saas-b2b/migrate-1 Succeeded False" -- "$render" local-lite
expect_status "a completed pod" ok

# The port is the one of local/tasks/local.yml, not a number of the script.
make_render "$work/port"
sed -i.bak -E 's/^  GATEWAY_HTTP_PORT: "18080"$/  GATEWAY_HTTP_PORT: "28080"/' "$work/port/local/tasks/local.yml"
grep -q -F -e 'GATEWAY_HTTP_PORT: "28080"' "$work/port/local/tasks/local.yml" ||
  fail "the test could not change the port of local/tasks/local.yml"
run_boot port -- "$work/port" local-lite
expect_status "another port" ok
expect_log "another port" "http://127.0.0.1:28080/api/healthz"

# --- failures, each named, each followed by task down --------------------------------

run_boot up-fails FAKE_TASK_UP_STATUS=1 FAKE_PODS="saas-b2b/api-1 Pending False
saas-b2b/postgres-0 Running True" -- "$render" both-lite
expect_status "task up fails" failed
expect_out "task up fails" "boot-render: both-lite: up:"
expect_out "task up fails" "saas-b2b/api-1"
expect_log "task up fails" "task down"
expect_no_log "task up fails" "curl "

run_boot pod-not-ready FAKE_PODS="$READY_PODS
saas-b2b/cache-1 Running False" -- "$render" local-standard
expect_status "a pod not ready" failed
expect_out "a pod not ready" "boot-render: local-standard: pods:"
expect_out "a pod not ready" "saas-b2b/cache-1"
expect_log "a pod not ready" "task down"
expect_no_log "a pod not ready" "curl "

run_boot pod-failed FAKE_PODS="$READY_PODS
saas-b2b/api-2 Failed False" -- "$render" local-lite
expect_status "a failed pod" failed
expect_out "a failed pod" "saas-b2b/api-2"

run_boot no-pods FAKE_PODS="" -- "$render" local-lite
expect_status "no pod at all" failed
expect_out "no pod at all" "boot-render: local-lite: pods:"

run_boot kubectl-fails FAKE_KUBECTL_STATUS=1 -- "$render" local-lite
expect_status "kubectl cannot read the pods" failed
expect_out "kubectl cannot read the pods" "boot-render: local-lite: pods:"
expect_log "kubectl cannot read the pods" "task down"

run_boot healthz-503 FAKE_HTTP_CODE=503 -- "$render" local-lite
expect_status "the API answers 503" failed
expect_out "the API answers 503" "boot-render: local-lite: healthz:"
expect_out "the API answers 503" "/api/healthz"
expect_out "the API answers 503" "503"
expect_log "the API answers 503" "task down"

run_boot healthz-none FAKE_HTTP_CODE=000 -- "$render" local-lite
expect_status "no answer from the gateway" failed
expect_out "no answer from the gateway" "boot-render: local-lite: healthz:"
expect_log "no answer from the gateway" "task down"

run_boot down-fails FAKE_TASK_DOWN_STATUS=1 -- "$render" local-lite
expect_status "task down fails" failed
expect_out "task down fails" "boot-render: local-lite: down:"

if [ "$failures" -gt 0 ]; then
  printf '%s failure(s).\n' "$failures"
  exit 1
fi
printf 'boot-render-test: all cases pass.\n'
