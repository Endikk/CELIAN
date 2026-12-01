#!/usr/bin/env bash
# Node restart with the data of Postgres, on the golden repo (spec 001, T160,
# FR-017; ADR-012 follow-up). Runs on a cluster that task up started: it
# writes a row, stops and starts the node container, then reads what came back.
#
# Usage: tests/bench/demo-node-restart.sh OUTDIR
# OUTDIR is a new folder for the raw readings:
#   meta.tsv      date, engine, kind, SHA, profile of the cluster
#   before.tsv    UID, restart count and PVC of postgres-0, the row written
#   restart.tsv   seconds: docker stop, docker start, API server answering,
#                 node Ready, postgres-0 Ready; the exit code and seconds of
#                 the task up that resumes the cluster
#   after.tsv     UID, restart count and PVC of postgres-0, the rows read back
#   steps.log     the output of the resuming task up
#
# What it touches: one table, demo_node_restart, in the database app, as the
# user of the Secret db-auth (the password is read inside the pod, as the e2e
# tests do: it never reaches this machine). The table stays after the run: it
# lives in the volume of the cluster and goes away with task down.
# Commands that stop or start a container: docker stop and docker start, on
# the node container of the project alone (saas-b2b-control-plane), after a
# check of its kind label. Nothing else is stopped, started or removed.
set -euo pipefail

CLUSTER="saas-b2b"
NODE="$CLUSTER-control-plane"
CONTEXT="kind-$CLUSTER"
NAMESPACE="saas-b2b"
POD="postgres-0"
KUBE_WAIT_SECONDS=300

die() {
  printf 'demo-node-restart: %s\n' "$1" >&2
  exit 1
}

out="${1:-}"
[ -n "$out" ] || die "usage: tests/bench/demo-node-restart.sh OUTDIR"
[ ! -e "$out" ] || die "$out exists: give a new folder, readings are never overwritten."
for tool in docker kubectl kind task; do
  command -v "$tool" >/dev/null 2>&1 || die "$tool is not on PATH."
done

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
golden="$root/golden/saas-b2b"
kubeconfig="${HOME:?}/.kube/kind-$CLUSTER"
[ -f "$kubeconfig" ] || die "no kubeconfig of the project: run task up first."
kind get clusters 2>/dev/null | grep -qx "$CLUSTER" || die "the cluster $CLUSTER does not exist: run task up first."
label="$(docker container inspect --format '{{index .Config.Labels "io.x-k8s.kind.cluster"}}' "$NODE" 2>/dev/null || true)"
[ "$label" = "$CLUSTER" ] || die "the container $NODE does not carry the kind label of $CLUSTER: nothing was stopped."

mkdir -p "$out"
out="$(CDPATH='' cd -- "$out" && pwd)"

kube() {
  kubectl --kubeconfig "$kubeconfig" --context "$CONTEXT" "$@"
}

# psql in the container of Postgres, as the user of db-auth, on the database app.
sql() {
  # shellcheck disable=SC2016 # expanded by bash in the pod
  kube --namespace "$NAMESPACE" exec "$POD" --container postgres -- \
    bash -c 'PGPASSWORD="$(cat /run/secrets/db-auth/password)" exec psql --host=postgres --port=5432 --username="$(cat /run/secrets/db-auth/username)" --dbname=app --no-password --no-psqlrc --tuples-only --no-align --set=ON_ERROR_STOP=1 --command="$1"' \
    db-query "$1"
}

pod_state() {
  printf 'pod_uid\t%s\n' "$(kube --namespace "$NAMESPACE" get pod "$POD" --output 'jsonpath={.metadata.uid}')"
  printf 'restart_count\t%s\n' "$(kube --namespace "$NAMESPACE" get pod "$POD" --output 'jsonpath={.status.containerStatuses[*].restartCount}')"
  printf 'pvc_uid\t%s\n' "$(kube --namespace "$NAMESPACE" get pvc "data-$POD" --output 'jsonpath={.metadata.uid}')"
  printf 'node_started_at\t%s\n' "$(docker container inspect --format '{{.State.StartedAt}}' "$NODE")"
}

{
  printf 'date_utc\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  printf 'host\t%s\n' "$(uname -srm)"
  printf 'engine\t%s\n' "$(docker info --format '{{.OperatingSystem}} {{.ServerVersion}} {{.Architecture}}')"
  printf 'kind\t%s\n' "$(kind version)"
  printf 'git_head\t%s\n' "$(git -C "$root" rev-parse HEAD)"
  printf 'node_image\t%s\n' "$(docker container inspect --format '{{.Config.Image}}' "$NODE")"
} >"$out/meta.tsv"

kube --namespace "$NAMESPACE" wait --for=condition=Ready "pod/$POD" --timeout=60s >/dev/null || die "$POD is not Ready: nothing was stopped."

stamp="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
sql "CREATE TABLE IF NOT EXISTS demo_node_restart (id serial PRIMARY KEY, written_at text NOT NULL)" >/dev/null
sql "INSERT INTO demo_node_restart (written_at) VALUES ('$stamp')" >/dev/null
{
  pod_state
  printf 'row_written\t%s\n' "$stamp"
  printf 'rows_before\t%s\n' "$(sql "SELECT string_agg(written_at, ',' ORDER BY id) FROM demo_node_restart")"
} >"$out/before.tsv"

restarts_before="$(kube --namespace "$NAMESPACE" get pod "$POD" --output 'jsonpath={.status.containerStatuses[0].restartCount}')"
# Whole seconds, from the start of docker stop.
t0="$(date +%s)"
docker stop "$NODE" >/dev/null
t_stop="$(date +%s)"
docker start "$NODE" >/dev/null
t_start="$(date +%s)"

wait_for() { # wait_for LABEL COMMAND...: whole seconds since t0, or "timeout"
  local deadline=$((t_start + KUBE_WAIT_SECONDS)) label="$1"
  shift
  while ! "$@" >/dev/null 2>&1; do
    if [ "$(date +%s)" -ge "$deadline" ]; then
      printf '%s\ttimeout\n' "$label" >>"$out/restart.tsv"
      return 1
    fi
    sleep 1
  done
  printf '%s\t%s\n' "$label" "$(($(date +%s) - t0))" >>"$out/restart.tsv"
}

{
  printf 'docker_stop_seconds\t%s\n' "$((t_stop - t0))"
  printf 'docker_start_seconds\t%s\n' "$((t_start - t_stop))"
} >"$out/restart.tsv"

wait_for api_server_answers kube get --raw /readyz || true
# The Ready condition of a pod is stale for a while after the node comes back,
# so the container must also have restarted: its count rises above the one
# read before the stop. (A first run counted the stale Ready as 16 s.)
# shellcheck disable=SC2329 # called by wait_for
postgres_back() {
  [ "$(kube --namespace "$NAMESPACE" get pod "$POD" --output 'jsonpath={.status.containerStatuses[0].restartCount}')" -gt "$restarts_before" ] &&
    kube --namespace "$NAMESPACE" wait --for=condition=Ready "pod/$POD" --timeout=1s
}
wait_for postgres_restarted_and_ready postgres_back || true

# The user's next move: task up on the cluster that is kept.
up_start="$(date +%s)"
status=0
(cd "$golden" && task up) >"$out/steps.log" 2>&1 || status=$?
printf 'resume_task_up_exit\t%s\nresume_task_up_seconds\t%s\n' "$status" "$(($(date +%s) - up_start))" >>"$out/restart.tsv"
printf 'resume_ready_line\t%s\n' "$(grep -m1 '^Ready:' "$out/steps.log" || true)" >>"$out/restart.tsv"

{
  pod_state
  printf 'rows_after\t%s\n' "$(sql "SELECT string_agg(written_at, ',' ORDER BY id) FROM demo_node_restart" 2>&1 || true)"
} >"$out/after.tsv"

printf 'demo-node-restart: done, task up exit %s. Readings in %s\n' "$status" "$out"
exit "$status"
