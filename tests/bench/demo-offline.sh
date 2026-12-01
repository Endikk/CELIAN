#!/usr/bin/env bash
# D05 of the golden repo (spec 001, T156; SC-009; ADR-011, follow-up for Lucas):
# T1 and T2 on a machine that is really cut from the network, build included.
#
# Usage:
#   tests/bench/demo-offline.sh prepare OUTDIR   online: fill the mirror and the
#                                                 build cache, check what the
#                                                 offline run needs. Leaves the
#                                                 standard cluster running.
#   tests/bench/demo-offline.sh check            read-only: says whether the
#                                                 network is cut (no start).
#   tests/bench/demo-offline.sh run OUTDIR       offline: T1 and T2 in the
#                                                 standard profile, then in lite.
# OUTDIR is a new folder, outside the repository, for the raw readings.
#
# The run needs the machine itself cut: Wi-Fi and Ethernet off, VPN off, no
# tethering. It refuses to start while one registry, the npm registry, NuGet or
# the Alpine mirror still answers on port 443. The cut of the tests of the
# repository (E10) cuts the node only, and leaves docker build online.
#
# T1: task up again on the running cluster. T2: task down (the mirror volume
# stays), then task up creates the cluster again. Both must exit 0 with the
# line "Ready:" (the API and the front answer through the gateway). Every task
# up builds the API and the front with docker build, which must find every
# layer in the cache: the front's runtime stage runs apk add, the API's
# stages run dotnet restore and npm ci, none of which can run offline.
#
# Files in OUTDIR: meta.tsv, one folder per step (<profile>-<step>/) with
# steps.log and exit, results.tsv (one line per step: profile, step, exit,
# seconds, the Ready line), cut.tsv (what each host answered), and, for
# prepare, builds.tsv and bases.tsv.
#
# Commands that create or remove a container, a volume or a cluster are those
# of task up and task down, on the names of the project. This script runs no
# docker run, no docker exec, no curl and no wget. Its docker pull calls fetch
# the base images by digest, and its docker build calls
# (prepare) only re-run the project's own builds, with --quiet off, to read
# whether every step is CACHED, and tag nothing.
set -uo pipefail

CLUSTER_NAME="saas-b2b"
HOSTS="registry-1.docker.io auth.docker.io index.docker.io ghcr.io quay.io mcr.microsoft.com registry.npmjs.org api.nuget.org dl-cdn.alpinelinux.org"
PORT=443
CONNECT_SECONDS=3

die() {
  printf 'demo-offline: %s\n' "$1" >&2
  exit 1
}

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
golden="$root/golden/saas-b2b"
for tool in docker task kind kubectl nc; do
  command -v "$tool" >/dev/null 2>&1 || die "$tool is not on PATH."
done

# check_cut: prints one line per host, "cut" or "REACHABLE", and returns 0 when
# every host is cut. A host that does not resolve counts as cut.
check_cut() {
  local host reachable=0
  for host in $HOSTS; do
    if nc -z -w "$CONNECT_SECONDS" "$host" "$PORT" >/dev/null 2>&1; then
      printf '%s\tREACHABLE\n' "$host"
      reachable=$((reachable + 1))
    else
      printf '%s\tcut\n' "$host"
    fi
  done
  [ "$reachable" -eq 0 ]
}

new_outdir() {
  [ -n "${1:-}" ] || die "give a new OUTDIR."
  [ ! -e "$1" ] || die "$1 exists: give a new folder, readings are never overwritten."
  case "$(CDPATH='' cd -- "$(dirname -- "$1")" && pwd)/" in
    "$root"/*) die "OUTDIR must be outside the repository." ;;
  esac
  mkdir -p "$1"
  out="$(CDPATH='' cd -- "$1" && pwd)"
}

write_meta() {
  {
    printf 'mode\t%s\n' "$1"
    printf 'date_utc\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    printf 'host\t%s\n' "$(uname -srm)"
    printf 'engine\t%s\n' "$(docker info --format '{{.OperatingSystem}} {{.ServerVersion}} {{.Architecture}}')"
    printf 'engine_memory_bytes\t%s\n' "$(docker info --format '{{.MemTotal}}')"
    printf 'kind\t%s\n' "$(kind version)"
    printf 'git_head\t%s\n' "$(git -C "$root" rev-parse HEAD)"
    printf 'git_dirty\t%s\n' "$(git -C "$root" status --porcelain | grep -c . || true)"
  } >"$out/meta.tsv"
}

cluster_exists() {
  kind get clusters 2>/dev/null | grep -qx "$CLUSTER_NAME"
}

# step PROFILE NAME TASK...: runs a task in golden/saas-b2b, records its exit,
# its seconds, and the Ready line.
step() {
  local profile="$1" name="$2" dir t0 status=0 ready
  shift 2
  dir="$out/$profile-$name"
  mkdir -p "$dir"
  t0="$(date +%s)"
  (cd "$golden" && PROFILE="$profile" "$@") >"$dir/steps.log" 2>&1 || status=$?
  printf '%s\n' "$status" >"$dir/exit"
  ready="$(grep -m1 '^Ready:' "$dir/steps.log" || true)"
  printf '%s\t%s\t%s\t%s\t%s\n' "$profile" "$name" "$status" "$(($(date +%s) - t0))" "$ready" >>"$out/results.tsv"
  printf '%s %s: exit %s, %s s\n' "$profile" "$name" "$status" "$(($(date +%s) - t0))"
  return 0
}

# The base images of the API and the front: every FROM of the two Dockerfiles.
base_images() {
  awk 'toupper($1) == "FROM" && $2 ~ /@sha256:/ { print $2 }' \
    "$golden/src/Api/Dockerfile" "$golden/src/front/Dockerfile" | sort -u
}

prepare() {
  new_outdir "${1:-}"
  write_meta prepare
  printf 'This phase needs the network. Standard profile, then a check of the cache.\n'
  cluster_exists && die "the cluster $CLUSTER_NAME exists: run task down first, so that the first start is the one measured."

  step standard online-up task up
  [ "$(cat "$out/standard-online-up/exit")" = 0 ] || die "task up failed online: see $out/standard-online-up/steps.log. Nothing to prepare."

  # 1. The base images must be in the engine: a docker build offline resolves
  # them locally or not at all. BuildKit keeps a stage base in its own cache
  # without putting it in the image store (seen on 2026-12-01: the SDK, the
  # ASP.NET runtime and node were absent after a full task up), so prepare
  # pulls each one by its digest while the network is there.
  : >"$out/bases.tsv"
  local ref missing=0
  while IFS= read -r ref; do
    docker image inspect "$ref" >/dev/null 2>&1 || docker pull --quiet "$ref" >/dev/null 2>&1 || true
    if docker image inspect "$ref" >/dev/null 2>&1; then
      printf '%s\tpresent\n' "$ref" >>"$out/bases.tsv"
    else
      printf '%s\tABSENT\n' "$ref" >>"$out/bases.tsv"
      missing=$((missing + 1))
    fi
  done < <(base_images)

  # 2. A second build of each runtime stage must be fully cached, the apk add
  # of the front included: that is the build that has to pass offline. The
  # context and the Dockerfile are those of task up (local/scripts/app.sh,
  # API_CONTEXT and FRONT_CONTEXT): the API builds from src, with
  # Api/Dockerfile. A step is a "[stage n/m]" line that is not a FROM; the
  # "[internal]" lines and the FROM lines resolve the bases, checked above.
  : >"$out/builds.tsv"
  local name context dockerfile log total cached
  for name in api:src:Api/Dockerfile front:src/front:Dockerfile; do
    context="$(printf '%s' "$name" | cut -d: -f2)"
    dockerfile="$(printf '%s' "$name" | cut -d: -f3)"
    log="$out/build-${name%%:*}.log"
    docker build --progress=plain --target runtime --file "$golden/$context/$dockerfile" "$golden/$context" >"$log" 2>&1
    total="$(grep -E '^#[0-9]+ \[[a-z0-9-]+ [0-9]+/[0-9]+\]' "$log" | grep -c -v -E '\] FROM ' || true)"
    cached="$(grep -c -E '^#[0-9]+ CACHED' "$log" || true)"
    printf '%s\tsteps\t%s\tcached\t%s\n' "${name%%:*}" "$total" "$cached" >>"$out/builds.tsv"
  done

  printf '\nBases absent from the engine: %s (bases.tsv).\n' "$missing"
  printf 'Builds, steps and cached steps (builds.tsv):\n'
  cat "$out/builds.tsv"
  printf '\nThe standard cluster is running. Now cut the network (Wi-Fi, Ethernet, VPN),\nthen: tests/bench/demo-offline.sh run OUTDIR2\n'
}

run() {
  new_outdir "${1:-}"
  write_meta run
  if ! check_cut >"$out/cut.tsv"; then
    cat "$out/cut.tsv"
    rm -rf "$out"
    die "the network is not cut: a host above answers. Nothing was started, $1 removed."
  fi
  cat "$out/cut.tsv"
  : >"$out/results.tsv"
  printf 'profile\tstep\texit\tseconds\tready\n' >"$out/results.tsv"

  # Standard: the cluster that prepare left running is T1's; then T2.
  if cluster_exists; then
    step standard T1 task up
  else
    printf 'No running cluster: T1 of the standard profile is skipped, its line stays empty.\n'
    printf 'standard\tT1\tnot run\t\tno running cluster\n' >>"$out/results.tsv"
  fi
  step standard down-for-T2 task down
  step standard T2 task up

  # Lite: a first start offline (cluster new), T1, then T2.
  step lite down task down
  step lite first task up
  step lite T1 task up
  step lite down-for-T2 task down
  step lite T2 task up

  step lite final-down task down
  printf '\nWithout a network at the end of the run?\n'
  check_cut >"$out/cut-after.tsv" || printf 'A host answers now: the network came back during the run; say so in the report.\n'
  printf '\nResults (results.tsv):\n'
  cat "$out/results.tsv"
  printf '\nReconnect, then give the folder %s to the DSI.\n' "$out"
}

case "${1:-}" in
  prepare) prepare "${2:-}" ;;
  check)
    check_cut
    ;;
  run) run "${2:-}" ;;
  *) die "usage: tests/bench/demo-offline.sh prepare OUTDIR | check | run OUTDIR" ;;
esac
