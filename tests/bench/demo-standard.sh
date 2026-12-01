#!/usr/bin/env bash
# Measures one start of the standard profile of the golden repo (spec 001,
# T153, T154; D02; research RS-19). Reads the method of
# specs/001-golden-repo-saas-b2b/demo-protocol.md.
#
# Usage: [DEMO_PROFILE=standard|lite|auto] tests/bench/demo-standard.sh MODE OUTDIR
#   cold    first start on a machine with no cluster, no mirror container and
#           no mirror volume of the project
#   warm    task down (the mirror volume stays), then task up
#   resume  task up on the cluster that is already running
# OUTDIR is a new folder: it receives the raw readings, one file per kind.
# DEMO_PROFILE forces the profile of task up (default standard); auto leaves
# PROFILE unset, so that the preflight picks the profile from the memory the
# engine declares (D03: the lite profile on an engine capped like a laptop).
#
# Written files: meta.tsv (machine, engine, interface, dates), before.images
# and after.images (engine images, id, name, bytes), pinned.tsv (the node and
# mirror images, by digest: bytes or absent, before and after), steps.log (the output of
# task up), memory.tsv (one line per sample: epoch, container, MiB), net.tsv
# (host interface counters before and after), netio.tsv (bytes received by the node
# and the mirror container), net-samples.tsv (the host counter
# every 5 s), summary.tsv (the figures).
#
# What it does not do: it does not clean the machine, and it does not stop
# the cluster it started. Sampling is `docker stats --no-stream` of the node
# and of the mirror in a loop, during task up and then for REST_SECONDS.
# The bytes of the host interface count every program of the host, so they
# are an upper bound of the download, not a measure of it.
set -euo pipefail

CLUSTER_NAME="saas-b2b"
NODE_CONTAINER="$CLUSTER_NAME-control-plane"
MIRROR_CONTAINER="saas-b2b-mirror"
MIRROR_VOLUME="saas-b2b-mirror"
REST_SECONDS=120

die() {
  printf 'demo-standard: %s\n' "$1" >&2
  exit 1
}

DEMO_PROFILE="${DEMO_PROFILE:-standard}"
case "$DEMO_PROFILE" in
  standard | lite | auto) ;;
  *) die "DEMO_PROFILE must be standard, lite or auto." ;;
esac
NET_SAMPLE_SECONDS=5

mode="${1:-}"
out="${2:-}"
case "$mode" in
  cold | warm | resume) ;;
  *) die "usage: tests/bench/demo-standard.sh cold|warm|resume OUTDIR" ;;
esac
[ -n "$out" ] || die "usage: tests/bench/demo-standard.sh cold|warm|resume OUTDIR"
[ ! -e "$out" ] || die "$out exists: give a new folder, readings are never overwritten."

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
golden="$root/golden/saas-b2b"
for tool in docker task kind; do
  command -v "$tool" >/dev/null 2>&1 || die "$tool is not on PATH."
done

mkdir -p "$out"
out="$(CDPATH='' cd -- "$out" && pwd)"

cluster_exists() {
  kind get clusters 2>/dev/null | grep -qx "$CLUSTER_NAME"
}

volume_exists() {
  docker volume inspect "$MIRROR_VOLUME" >/dev/null 2>&1
}

container_exists() {
  docker container inspect "$MIRROR_CONTAINER" >/dev/null 2>&1
}

case "$mode" in
  cold)
    if cluster_exists || container_exists || volume_exists; then
      die "cold needs no cluster, no mirror container and no mirror volume of the project: run task down, then task mirror:purge."
    fi
    ;;
  warm)
    volume_exists || die "warm needs the mirror volume: run a cold start first."
    if cluster_exists || container_exists; then
      die "warm starts after task down: run it first."
    fi
    ;;
  resume)
    cluster_exists || die "resume needs the running cluster."
    ;;
esac

# The interface that carries the default route, and its received bytes.
interface="$(route -n get default 2>/dev/null | awk '/interface:/ { print $2; exit }')"

received_bytes() {
  [ -n "$interface" ] || {
    printf 'unknown'
    return 0
  }
  netstat -ib -I "$interface" 2>/dev/null | awk 'NR > 1 && $3 ~ /^<Link/ { print $(NF - 4); exit }'
}

epoch() {
  date +%s
}

image_list() {
  docker image ls --no-trunc --format '{{.ID}}\t{{.Repository}}:{{.Tag}}\t{{.Size}}' | sort -u
}

# The node image and the mirror image are named by digest, and `docker image
# ls` does not list an image of that kind on every engine (OrbStack 29.8.2
# does not). Their presence is read by `docker image inspect` on the two
# references that the repository pins: size in bytes, or "absent".
pinned_refs() {
  awk '$1 == "image:" && $2 ~ /^kindest\/node:/ { print $2 }' "$golden/local/kind/cluster.yaml"
  awk '$1 == "MIRROR_IMAGE:" { print $2 }' "$golden/local/tasks/local.yml"
}

record_pinned() {
  local ref size
  while IFS= read -r ref; do
    size="$(docker image inspect --format '{{.Size}}' "$ref" 2>/dev/null || printf 'absent')"
    printf '%s\t%s\t%s\n' "$1" "$ref" "$size" >>"$out/pinned.tsv"
  done < <(pinned_refs)
}

{
  printf 'mode\t%s\n' "$mode"
  printf 'date_utc\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  printf 'host\t%s\n' "$(uname -srm)"
  printf 'engine\t%s\n' "$(docker info --format '{{.OperatingSystem}} {{.ServerVersion}} {{.Architecture}}')"
  printf 'engine_memory_bytes\t%s\n' "$(docker info --format '{{.MemTotal}}')"
  printf 'engine_cpus\t%s\n' "$(docker info --format '{{.NCPU}}')"
  printf 'kind\t%s\n' "$(kind version)"
  printf 'interface\t%s\n' "${interface:-unknown}"
  printf 'git_head\t%s\n' "$(git -C "$root" rev-parse HEAD)"
  printf 'demo_profile\t%s\n' "$DEMO_PROFILE"
} >"$out/meta.tsv"

image_list >"$out/before.images"
record_pinned before
printf 'before\t%s\t%s\n' "$(epoch)" "$(received_bytes)" >"$out/net.tsv"

# Sampler: one line per container and per sample, until the file stop exists.
# Every running container is read, then only the two of the project are kept:
# docker stats stops on a name that does not exist yet.
sampler() {
  local now name usage
  while [ ! -e "$out/stop" ]; do
    now="$(epoch)"
    docker stats --no-stream --format '{{.Name}}	{{.MemUsage}}' 2>/dev/null |
      while IFS=$'\t' read -r name usage; do
        if [ "$name" = "$NODE_CONTAINER" ] || [ "$name" = "$MIRROR_CONTAINER" ]; then
          printf '%s\t%s\t%s\n' "$now" "$name" "$usage"
        fi
      done >>"$out/memory.raw" || true
  done
}

# Network sampler: received bytes of the default interface every
# NET_SAMPLE_SECONDS, for the rate during the pulls (net-samples.tsv: epoch,
# bytes). Same upper-bound caveat as net.tsv.
net_sampler() {
  while [ ! -e "$out/stop" ]; do
    printf '%s\t%s\n' "$(epoch)" "$(received_bytes)" >>"$out/net-samples.tsv"
    sleep "$NET_SAMPLE_SECONDS"
  done
}

: >"$out/memory.raw"
sampler &
sampler_pid=$!
net_sampler &
net_pid=$!
cleanup() {
  : >"$out/stop"
  wait "$sampler_pid" 2>/dev/null || true
  wait "$net_pid" 2>/dev/null || true
}
trap cleanup EXIT

start="$(epoch)"
printf 'task_up_start\t%s\n' "$start" >>"$out/meta.tsv"
status=0
if [ "$DEMO_PROFILE" = auto ]; then
  (cd "$golden" && env -u PROFILE task up) >"$out/steps.log" 2>&1 || status=$?
else
  (cd "$golden" && PROFILE="$DEMO_PROFILE" task up) >"$out/steps.log" 2>&1 || status=$?
fi
end="$(epoch)"
printf 'task_up_end\t%s\ntask_up_exit\t%s\n' "$end" "$status" >>"$out/meta.tsv"

# Bytes received by the node and by the mirror container (docker stats, NET
# I/O): the mirror counts what it pulled from the registries, the node what it
# pulled from the mirror. Unlike the host interface, no other program of the
# host is in it. The mirror container is new at every task up, so its counter
# starts at zero. Written to netio.tsv: label, container, "<in> / <out>".
record_netio() {
  docker stats --no-stream --format '{{.Name}}	{{.NetIO}}' 2>/dev/null |
    awk -F '\t' -v label="$1" -v node="$NODE_CONTAINER" -v mirror="$MIRROR_CONTAINER" \
      '$1 == node || $1 == mirror { print label "\t" $1 "\t" $2 }' >>"$out/netio.tsv"
}

printf 'after_up\t%s\t%s\n' "$(epoch)" "$(received_bytes)" >>"$out/net.tsv"
record_netio after_up

if [ "$status" -eq 0 ]; then
  sleep "$REST_SECONDS"
fi
printf 'after_rest\t%s\t%s\n' "$(epoch)" "$(received_bytes)" >>"$out/net.tsv"
record_netio after_rest

cleanup
trap - EXIT

image_list >"$out/after.images"
record_pinned after

# memory.raw: epoch, container, "<used> / <limit>" -> memory.tsv: epoch,
# container, used in MiB.
awk -F '\t' '
  function mib(s,   n, unit) {
    n = s + 0
    unit = s
    sub(/^[0-9.]+/, "", unit)
    if (unit == "GiB") return n * 1024
    if (unit == "MiB") return n
    if (unit == "KiB") return n / 1024
    if (unit == "B") return n / 1048576
    return -1
  }
  { split($3, parts, " / "); printf "%s\t%s\t%.1f\n", $1, $2, mib(parts[1]) }
' "$out/memory.raw" >"$out/memory.tsv"

mirror_volume="$(docker system df -v --format '{{range .Volumes}}{{.Name}}={{.Size}};{{end}}' | tr ';' '\n' | awk -F= -v v="$MIRROR_VOLUME" '$1 == v { print $2 }')"

# Peak of the node and of the mirror from the start of task up, and the mean
# of the rest window (the samples taken after task up ended).
awk -F '\t' -v end="$end" -v node="$NODE_CONTAINER" '
  { if ($2 == node) { name = "node" } else { name = "mirror" } }
  $3 >= 0 {
    if ($3 > peak[name]) peak[name] = $3
    if ($1 > end) { sum[name] += $3; count[name]++; if ($3 > restmax[name]) restmax[name] = $3 }
  }
  END {
    for (name in peak) {
      printf "peak_%s_mib\t%.1f\n", name, peak[name]
      if (count[name] > 0) {
        printf "rest_%s_mean_mib\t%.1f\n", name, sum[name] / count[name]
        printf "rest_%s_max_mib\t%.1f\n", name, restmax[name]
      }
    }
  }
' "$out/memory.tsv" | sort >"$out/summary.tsv"

{
  printf 'task_up_seconds\t%s\n' "$((end - start))"
  printf 'mirror_volume\t%s\n' "${mirror_volume:-unknown}"
  printf 'new_images\t%s\n' "$(comm -13 "$out/before.images" "$out/after.images" | grep -c . || true)"
  # What task up announced: the profile it retained and the line that says the
  # API and the front answered through the gateway (empty when it failed).
  printf 'profile_line\t%s\n' "$(grep -m1 '^Profile:' "$out/steps.log" || true)"
  printf 'ready_line\t%s\n' "$(grep -m1 '^Ready:' "$out/steps.log" || true)"
} >>"$out/summary.tsv"

printf 'demo-standard: %s done, task up exit %s, %s s. Readings in %s\n' "$mode" "$status" "$((end - start))" "$out"
exit "$status"
