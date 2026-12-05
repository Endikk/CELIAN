#!/usr/bin/env bash
# BENCH-018: language and framework of the API of the SaaS B2B blueprint.
# Three prototypes with the same contract (tests/bench/bench-018/<option>):
#   dotnet   ASP.NET Core 10, on the chiseled image of the golden repo (option A)
#   fastapi  Python 3.13, FastAPI on Uvicorn, distroless image (option B)
#   django   Python 3.13, Django on Gunicorn, distroless image (option C)
# Each one serves GET /api/healthz, GET /api/readyz (Postgres and Valkey), and
# GET and POST /api/notes behind an RS256 token checked against a test public
# key, with a notes table in Postgres.
# Phases (PHASES, default "static base kind"; "bases" on demand):
#   static  per option: build of the stage "runtime", size, contents of the root
#           file system (tar export, nothing is run), Trivy three times
#           (vulnerabilities) and a CycloneDX SBOM (components);
#   base    per option: compressed size of the base image of the stage
#           "runtime", per architecture, read at the registry;
#   kind    one kind cluster, Postgres and Valkey as fixtures, a test key pair
#           and a token drawn by openssl, then per option and per run: the API
#           from kubectl apply to Ready on /api/readyz, /api/healthz,
#           /api/readyz and an unauthenticated /api/notes read through the API
#           server, 20 notes written by fortio, memory at rest, then a fixed
#           load (1000 GET /api/notes, 10 connections, 100 per second) sent by
#           fortio inside the cluster, CPU used and memory after it, and a
#           second load at the highest rate, for 10 s, for the throughput.
#   bases   for the sensitivity, not scored: compressed size per architecture of
#           the runtime bases, of two other Python bases (ubuntu/python
#           chiseled, python slim) and of the build images, read at the
#           registry; Trivy on each runtime base from the registry, linux/amd64;
#           each prototype built for linux/amd64 too (amd64.tsv), nothing run.
# Usage: tests/bench/bench-018-api.sh [TRIAL_DIR]
#   TRIAL_DIR, if given, must be missing or empty (default: a new mktemp -d).
#   Environment:
#     OPTIONS="dotnet fastapi django"   options, in order
#     PHASES="static base kind"
#     RUNS=3            runs per option and per measure (plus a warm-up run 0)
#     IDLE_WAIT=20      seconds between "ready" and the first memory sample
#     ALLOW_BATTERY=0   1 lets the script run on battery while the charge stays
#                       at or above MIN_BATTERY (default 25) percent
#     BENCH_LOCK=DIR    optional lock directory shared with other benchmarks:
#                       created with mkdir right after the start-up checks
#                       (exit code 75 if it exists), removed by the EXIT trap
#                       only if this run created it
#   Results (TSV) in TRIAL_DIR: versions.tsv, images.tsv, contents.tsv,
#   vulns.tsv, sbom.tsv, registry.tsv, runs.tsv, memory.tsv, cpu.tsv, load.tsv,
#   power.tsv, summary.tsv, bases.tsv, basevulns.tsv, amd64.tsv; command output in
#   TRIAL_DIR/logs/, Trivy and fortio reports
#   in TRIAL_DIR/reports/.
# Needs: bash >= 3.2, docker with buildx, trivy 0.76.2, kind 0.33.0, kubectl, jq,
#   openssl, tar, awk. gdate for the clock when present.
#
# Safety:
#   - the cluster is named celian-bench-018; the script refuses to start if it
#     exists. Its EXIT trap is set after the start-up checks and deletes only
#     that cluster, the images this script built, the key pair and the token,
#     and the Trivy cache of the trial;
#   - umask 077; KUBECONFIG is a file of TRIAL_DIR: ~/.kube is not touched;
#   - the passwords of the fixtures come from /dev/urandom through a pipe to
#     kubectl. The test key pair is drawn by openssl into TRIAL_DIR/keys and
#     removed at exit; the token reaches the cluster through a pipe, as a
#     Secret, and fortio reads it from its environment;
#   - no docker run, exec, cp, create, start or stop. Docker builds, tags,
#     removes the images it built, and reads (inspect, buildx imagetools). The
#     node of kind is started by "kind create cluster" and removed by
#     "kind delete cluster";
#   - no curl, wget, python, node or perl on the host: the prototypes run in
#     their pods, and the load comes from fortio in a pod.
set -euo pipefail
umask 077

# --- Pinned versions ---------------------------------------------------------

readonly TRIVY_VERSION="0.76.2"
readonly KIND_VERSION="v0.33.0"
readonly KIND_IMAGE="kindest/node:v1.36.4@sha256:099e049362a1526b2db71494e1947aae99bd16290d7c895f2b7ea312e3cbfaed"
# The base images of the stage "runtime", as the Dockerfiles pin them; the
# script checks that each Dockerfile still names its own.
readonly BASE_DOTNET="mcr.microsoft.com/dotnet/aspnet:10.0.15-noble-chiseled@sha256:bcdfe6b8e923ad3d05f01dfa805ab97c99d742823ce030856002a6db38122712"
readonly BASE_PYTHON="gcr.io/distroless/python3-debian13:nonroot@sha256:72de1dda9d4c52c370e2ef2d93c28e3e1a8193c92058b7dfa42bace38a83d114"
# Images read for the sensitivity only (phase "bases"), digests read on
# 2026-12-05 with docker buildx imagetools inspect: two other runtime bases
# for Python, and the build images that a first "task up" pulls.
readonly ALT_UBUNTU_PYTHON="docker.io/ubuntu/python:3.12-24.04_stable@sha256:a5d62cd654c7e51cccba6796022406e9fd81e1290ac18a773d9f0f97e8e0df1e"
readonly ALT_PYTHON_SLIM="docker.io/library/python:3.13-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7"
readonly BUILD_DOTNET_SDK="mcr.microsoft.com/dotnet/sdk:10.0.404@sha256:bef136a371963aaa46ec97882845ef6f54dec15728bb4b128b1c2a400ffbc9b4"
readonly BUILD_UV="ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f"

readonly CLUSTER="celian-bench-018"
readonly NODE="$CLUSTER-control-plane"
readonly IMAGE_REPO="celian-bench-018/api"
readonly API_URL="http://api.bench-api.svc.cluster.local/api/notes"
readonly TOKEN_ISSUER="https://issuer.bench-018.invalid"
readonly TOKEN_AUDIENCE="bench-018-api"
readonly TOKEN_SUBJECT="bench-018-user"
readonly TOKEN_TTL=10800
# Kubernetes puts the token of the Secret load-token in place of $(TOKEN) in the
# arguments of the fortio pod (dependent environment variables); the shell must not.
# shellcheck disable=SC2016
readonly AUTH_HEADER='Authorization: Bearer $(TOKEN)'
readonly SEED_NOTES=20
readonly LOAD_CALLS=1000
readonly LOAD_CONNECTIONS=10
readonly LOAD_QPS=100
readonly MAX_DURATION=10s
readonly SAMPLES=3
readonly SAMPLE_GAP=5
readonly AFTER_LOAD_WAIT=5
readonly CPU_SETTLE=5
readonly PAUSE_BETWEEN_RUNS=5
readonly CLUSTER_TIMEOUT=300
readonly FIXTURE_TIMEOUT=300
readonly READY_TIMEOUT=120
readonly LOAD_TIMEOUT=180

OPTIONS="${OPTIONS:-dotnet fastapi django}"
PHASES="${PHASES:-static base kind}"
RUNS="${RUNS:-3}"
IDLE_WAIT="${IDLE_WAIT:-20}"
BENCH_LOCK="${BENCH_LOCK:-}"
ALLOW_BATTERY="${ALLOW_BATTERY:-0}"
MIN_BATTERY="${MIN_BATTERY:-25}"
readonly OPTIONS PHASES RUNS IDLE_WAIT BENCH_LOCK ALLOW_BATTERY MIN_BATTERY

here="${BASH_SOURCE[0]}"
case "$here" in
  */*) here="${here%/*}" ;;
  *) here="." ;;
esac
ROOT="$(CDPATH='' cd -- "$here/../.." && pwd -P)"
readonly ROOT
readonly PROTOTYPES="$ROOT/tests/bench/bench-018"
readonly MANIFESTS="$PROTOTYPES/k8s"

TRIAL_DIR=""
LOGS=""
KCFG=""
LOCK_HELD=0
KIND_NETWORK_EXISTED=1
ENGINE_HOST=""
BUILT_TAGS=""

# --- Helpers -----------------------------------------------------------------

log() { printf '[bench-018 %s] %s\n' "$(date -u +%H:%M:%S)" "$*" >&2; }
die() {
  log "ERROR: $*"
  exit 1
}

if command -v gdate >/dev/null 2>&1; then
  readonly CLOCK="gdate"
  now() { gdate +%s.%N; }
else
  readonly CLOCK="date (1 s)"
  now() { date +%s; }
fi

seconds_between() { awk -v a="$1" -v b="$2" 'BEGIN { printf "%.2f", b - a }'; }
utc_now() { date -u +%Y-%m-%dT%H:%M:%SZ; }

tsv() {
  local file=$1
  shift
  local IFS=$'\t'
  printf '%s\n' "$*" >>"$TRIAL_DIR/$file"
}

median_range() {
  sort -n | awk '{ v[NR] = $1 } END {
    if (NR == 0) { print "-\t-"; exit }
    m = (NR % 2) ? v[(NR + 1) / 2] : (v[NR / 2] + v[NR / 2 + 1]) / 2
    printf "%.2f\t%.2f\n", m, v[NR] - v[1] }'
}

kube() { kubectl --kubeconfig "$KCFG" --context "kind-$CLUSTER" --request-timeout=30s "$@"; }

has_phase() {
  case " $PHASES " in
    *" $1 "*) return 0 ;;
    *) return 1 ;;
  esac
}

option_uid() {
  case $1 in
    dotnet) echo 1654 ;;
    fastapi | django) echo 65532 ;;
    *) return 1 ;;
  esac
}

option_base() {
  case $1 in
    dotnet) echo "$BASE_DOTNET" ;;
    fastapi | django) echo "$BASE_PYTHON" ;;
    *) return 1 ;;
  esac
}

# --- Start-up checks ---------------------------------------------------------

check_tools() {
  local tool
  for tool in docker jq tar awk openssl; do
    command -v "$tool" >/dev/null 2>&1 || die "$tool is not installed"
  done
  docker buildx version >/dev/null 2>&1 || die "docker buildx is missing"
  if has_phase static || has_phase bases; then
    command -v trivy >/dev/null 2>&1 || die "trivy is not installed"
    [ "$(trivy --version | awk 'NR == 1 { print $2 }')" = "$TRIVY_VERSION" ] ||
      die "trivy $TRIVY_VERSION is required (the version of the repo)"
  fi
  if has_phase kind; then
    command -v kind >/dev/null 2>&1 || die "kind is not installed"
    command -v kubectl >/dev/null 2>&1 || die "kubectl is not installed"
    [ "$(kind version | awk '{ print $2 }')" = "$KIND_VERSION" ] || die "kind $KIND_VERSION is required"
    if kind get clusters 2>/dev/null | grep -qx "$CLUSTER"; then
      die "the cluster $CLUSTER exists already: remove it first"
    fi
  fi
}

check_option() {
  local opt=$1
  option_uid "$opt" >/dev/null || die "unknown option: $opt"
  [ -f "$PROTOTYPES/$opt/Dockerfile" ] || die "no Dockerfile for $opt"
  grep -q -F "$(option_base "$opt")" "$PROTOTYPES/$opt/Dockerfile" ||
    die "$PROTOTYPES/$opt/Dockerfile does not pin $(option_base "$opt")"
}

record_versions() {
  tsv versions.tsv started "$(utc_now)"
  tsv versions.tsv machine "$(sysctl -n hw.model 2>/dev/null || echo unknown)"
  tsv versions.tsv cpu "$(sysctl -n machdep.cpu.brand_string 2>/dev/null || echo unknown)" "$(sysctl -n hw.ncpu 2>/dev/null || echo ?) cores"
  tsv versions.tsv memory_bytes "$(sysctl -n hw.memsize 2>/dev/null || echo unknown)"
  tsv versions.tsv os "$(sw_vers -productName 2>/dev/null || uname -s) $(sw_vers -productVersion 2>/dev/null || uname -r)"
  tsv versions.tsv docker "$(docker version --format '{{.Server.Version}}' 2>/dev/null || echo unknown)" \
    "$(docker info --format '{{.OperatingSystem}} {{.NCPU}} CPU {{.MemTotal}} bytes {{.Driver}}' 2>/dev/null || echo unknown)"
  tsv versions.tsv buildx "$(docker buildx version 2>/dev/null | awk '{ print $2 }')"
  tsv versions.tsv openssl "$(openssl version)"
  tsv versions.tsv clock "$CLOCK"
  tsv versions.tsv other_containers "$(docker ps --format '{{.Names}}' | tr '\n' ' ')"
  if has_phase static; then tsv versions.tsv trivy "$(trivy --version | awk 'NR == 1 { print $2 }')"; fi
  if has_phase kind; then
    tsv versions.tsv kind "$(kind version | awk '{ print $2 }')"
    tsv versions.tsv kubectl "$(kubectl version --client -o json 2>/dev/null | jq -r '.clientVersion.gitVersion')"
    tsv versions.tsv kind_node "$KIND_IMAGE"
    tsv versions.tsv fortio "$(awk '/image: .*fortio/ { print $2 }' "$MANIFESTS/load/pod.yaml")"
  fi
}

find_engine() {
  if [ -n "${DOCKER_HOST:-}" ]; then
    ENGINE_HOST="$DOCKER_HOST"
    return 0
  fi
  ENGINE_HOST="$(docker context inspect --format '{{.Endpoints.docker.Host}}' 2>/dev/null)" || ENGINE_HOST=""
  [ -n "$ENGINE_HOST" ] || die "no docker engine address: docker context inspect gives none"
}

# --- Lock, power, cleanup ------------------------------------------------------

acquire_lock() {
  [ -n "$BENCH_LOCK" ] || return 0
  if ! mkdir "$BENCH_LOCK" 2>/dev/null; then
    echo "lock $BENCH_LOCK is held: $(cat "$BENCH_LOCK/owner" 2>/dev/null || echo unknown owner)" >&2
    exit 75
  fi
  LOCK_HELD=1
  printf 'BENCH-018 [BENCH] %s pid %s\n' "$(utc_now)" "$$" >"$BENCH_LOCK/owner"
}

release_lock() {
  if [ "$LOCK_HELD" = 1 ]; then
    rm -f "$BENCH_LOCK/owner"
    rmdir "$BENCH_LOCK" 2>/dev/null || log "lock $BENCH_LOCK not empty, left in place"
    LOCK_HELD=0
  fi
}

power_state() {
  command -v pmset >/dev/null 2>&1 || {
    echo "n/a"
    return 0
  }
  pmset -g ps | awk 'NR == 1 { sub(/^Now drawing from /, ""); gsub(/\047/, ""); print }'
}

battery_percent() {
  command -v pmset >/dev/null 2>&1 || return 0
  pmset -g batt | grep -o '[0-9][0-9]*%' | sed -n 1p | tr -d '%'
}

# Refuses to go on off AC power, unless ALLOW_BATTERY=1 and the charge is at
# least MIN_BATTERY percent. Every check is recorded in power.tsv.
check_power() {
  local state percent
  state="$(power_state)"
  percent="$(battery_percent)"
  tsv power.tsv "$(utc_now)" "$1" "$state" "${percent:-n/a}"
  case "$state" in
    "n/a" | AC*) return 0 ;;
  esac
  [ "$ALLOW_BATTERY" = 1 ] || die "not on AC power ($state): plug the machine in, or set ALLOW_BATTERY=1"
  [ "${percent:-0}" -ge "$MIN_BATTERY" ] || die "battery at ${percent:-unknown}%, below MIN_BATTERY=$MIN_BATTERY: plug the machine in"
}

cleanup() {
  local rc=$? tag
  trap - EXIT INT TERM
  set +e
  if has_phase kind && kind get clusters 2>/dev/null | grep -qx "$CLUSTER"; then
    log "cleanup: deleting the kind cluster $CLUSTER"
    kind delete cluster --name "$CLUSTER" --kubeconfig "$KCFG" >>"$LOGS/cleanup.log" 2>&1
  fi
  if [ "$KIND_NETWORK_EXISTED" = 0 ] && has_phase kind && docker network inspect kind >/dev/null 2>&1 &&
    [ "$(docker network inspect kind --format '{{len .Containers}}')" = 0 ]; then
    log "cleanup: removing the kind network created by this run"
    docker network rm kind >>"$LOGS/cleanup.log" 2>&1
  fi
  for tag in $BUILT_TAGS; do
    docker image rm "$tag" >>"$LOGS/cleanup.log" 2>&1
  done
  rm -rf "${TRIAL_DIR:?}/trivy-cache" "${TRIAL_DIR:?}/home" "${TRIAL_DIR:?}/keys"
  rm -f "${TRIAL_DIR:?}"/rootfs/*.tar
  release_lock
  log "results in $TRIAL_DIR"
  exit "$rc"
}

# --- Phase static ----------------------------------------------------------------

build_option() {
  local opt=$1 tag start end
  tag="$IMAGE_REPO:$opt"
  BUILT_TAGS="$BUILT_TAGS $tag"
  start=$(now)
  docker build --quiet --target runtime --tag "$tag" "$PROTOTYPES/$opt" >"$LOGS/build-$opt.log" 2>&1 || {
    cat "$LOGS/build-$opt.log" >&2
    die "the image $opt was not built"
  }
  end=$(now)
  tsv images.tsv "$opt" "$(docker image inspect --format '{{.Id}}' "$tag")" \
    "$(docker image inspect --format '{{.Size}}' "$tag")" "$(docker image inspect --format '{{.Architecture}}' "$tag")" \
    "$(docker image inspect --format '{{.Config.User}}' "$tag")" \
    "$(docker image inspect --format '{{json .Config.Entrypoint}}' "$tag")" "$(seconds_between "$start" "$end")"
}

# contents OPT: what the root file system of the built image holds, from a tar
# export of the stage runtime (nothing is run): shells, package managers,
# Python interpreters and dotnet hosts, files, bytes of the application layer.
contents_option() {
  local opt=$1 tarfile list sh pm py dn files app
  tarfile="$TRIAL_DIR/rootfs/$opt.tar"
  list="$TRIAL_DIR/rootfs/$opt.txt"
  docker build --quiet --target runtime --output "type=tar,dest=$tarfile" "$PROTOTYPES/$opt" \
    >"$LOGS/export-$opt.log" 2>&1 || die "the root file system of $opt was not exported"
  tar -tvf "$tarfile" >"$list"
  sh="$(grep -c -E ' (\./)?(usr/)?bin/(sh|bash|dash|ash)( ->.*)?$' "$list" || true)"
  pm="$(grep -c -E ' (\./)?usr/(local/)?bin/(apt|apt-get|dpkg|pip|pip3|uv)( ->.*)?$' "$list" || true)"
  py="$(grep -c -E ' (\./)?usr/(local/)?bin/python3(\.[0-9]+)?( ->.*)?$' "$list" || true)"
  dn="$(grep -c -E ' (\./)?usr/share/dotnet/dotnet( ->.*)?$' "$list" || true)"
  files="$(grep -c -v '^d' "$list" || true)"
  app="$(awk '$9 ~ /^(\.\/)?(app|deps)\// && $1 !~ /^d/ { s += $5 } END { print s + 0 }' "$list")"
  tsv contents.tsv "$opt" "$sh" "$pm" "$py" "$dn" "$files" "$app"
  rm -f "$tarfile"
}

# trivy_image REF OUT: report JSON of REF from the engine, with the options of
# the repo (tests/scan/scan-images.sh); the cache of the trial keeps the
# database between runs.
trivy_image() {
  env -i PATH="$PATH" HOME="$TRIAL_DIR/home" DOCKER_HOST="$ENGINE_HOST" trivy image --quiet --config '' \
    --cache-dir "$TRIAL_DIR/trivy-cache" --disable-telemetry --skip-version-check --skip-check-update \
    --ignorefile '' --scanners vuln --offline-scan --timeout 15m --exit-code 0 --format json \
    --output "$2" --image-src docker "$1"
}

trivy_sbom() {
  env -i PATH="$PATH" HOME="$TRIAL_DIR/home" DOCKER_HOST="$ENGINE_HOST" trivy image --quiet --config '' \
    --cache-dir "$TRIAL_DIR/trivy-cache" --disable-telemetry --skip-version-check --skip-check-update \
    --ignorefile '' --timeout 15m --image-src docker --format cyclonedx --output "$2" "$1"
}

# vuln_line FILE: severities, total, fixed, findings on OS packages, findings on
# language packages, detected OS.
vuln_line() {
  jq -r '
    ([.Results[]? | .Vulnerabilities[]?]) as $v
    | [ ([$v[] | select(.Severity == "CRITICAL")] | length),
        ([$v[] | select(.Severity == "HIGH")] | length),
        ([$v[] | select(.Severity == "MEDIUM")] | length),
        ([$v[] | select(.Severity == "LOW")] | length),
        ([$v[] | select(.Severity == "UNKNOWN")] | length),
        ($v | length),
        ([$v[] | select((.FixedVersion // "") != "")] | length),
        ([.Results[]? | select(.Class == "os-pkgs") | .Vulnerabilities[]?] | length),
        ([.Results[]? | select(.Class == "lang-pkgs") | .Vulnerabilities[]?] | length),
        ((.Metadata.OS.Family // "none") + " " + (.Metadata.OS.Name // "none")) ]
    | @tsv' "$1"
}

# unique_line FILE: unique CVE identifiers in all, and at HIGH or CRITICAL (a
# CVE is counted once even when several packages of the image carry it).
unique_line() {
  jq -r '[ ([.Results[]? | .Vulnerabilities[]? | .VulnerabilityID] | unique | length),
    ([.Results[]? | .Vulnerabilities[]? | select(.Severity == "HIGH" or .Severity == "CRITICAL") | .VulnerabilityID] | unique | length) ]
    | @tsv' "$1"
}

sbom_line() {
  jq -r '
    [ (.components | length),
      ([.components[] | select((.purl // "") | startswith("pkg:deb"))] | length),
      ([.components[] | select((.purl // "") | startswith("pkg:pypi"))] | length),
      ([.components[] | select((.purl // "") | startswith("pkg:nuget"))] | length),
      ([.components[] | select(.type == "library")] | length) ]
    | @tsv' "$1"
}

db_stamp() {
  [ -f "$TRIAL_DIR/trivy-cache/db/metadata.json" ] && jq -c . "$TRIAL_DIR/trivy-cache/db/metadata.json"
}

phase_static() {
  local opt run start end report
  for opt in $OPTIONS; do
    log "static: building $opt"
    build_option "$opt"
    contents_option "$opt"
    for run in $(seq 1 "$RUNS"); do
      report="$TRIAL_DIR/reports/trivy-$opt-$run.json"
      start=$(now)
      trivy_image "$IMAGE_REPO:$opt" "$report" >>"$LOGS/trivy.log" 2>&1 || die "trivy failed on $opt (run $run), see logs/trivy.log"
      end=$(now)
      # shellcheck disable=SC2046 # one TSV line, split on tabs on purpose
      tsv vulns.tsv "$opt" "$run" "$(seconds_between "$start" "$end")" $(vuln_line "$report") $(unique_line "$report")
    done
    trivy_sbom "$IMAGE_REPO:$opt" "$TRIAL_DIR/reports/$opt.cdx.json" >>"$LOGS/trivy.log" 2>&1 || die "trivy sbom failed on $opt"
    # shellcheck disable=SC2046
    tsv sbom.tsv "$opt" $(sbom_line "$TRIAL_DIR/reports/$opt.cdx.json")
  done
  tsv versions.tsv trivy_db "$(db_stamp)"
}

# --- Phase base ------------------------------------------------------------------

# compressed_size REF ARCH: sum of the layer sizes of the variant of the index
# REF for linux/ARCH, read at the registry, no pull.
compressed_size() {
  local index manifest_digest
  index="$(docker buildx imagetools inspect --raw "$1")"
  manifest_digest="$(printf '%s' "$index" | jq -r --arg a "$2" '.manifests[] | select(.platform.os == "linux" and .platform.architecture == $a) | .digest' | sed -n 1p)"
  [ -n "$manifest_digest" ] || {
    echo "-"
    return 0
  }
  docker buildx imagetools inspect --raw "${1%@*}@$manifest_digest" | jq -r '[.layers[].size] | add'
}

phase_base() {
  local opt
  for opt in $OPTIONS; do
    tsv registry.tsv "$opt" "$(option_base "$opt")" "$(compressed_size "$(option_base "$opt")" amd64)" \
      "$(compressed_size "$(option_base "$opt")" arm64)"
  done
}

# --- Phase bases (sensitivity) ---------------------------------------------------

# Label, reference and whether Trivy scans it (runtime bases only).
sensitivity_images() {
  printf '%s\t%s\t%s\n' \
    runtime-chiseled-dotnet "$BASE_DOTNET" scan \
    runtime-distroless-python "$BASE_PYTHON" scan \
    runtime-ubuntu-python "$ALT_UBUNTU_PYTHON" scan \
    runtime-python-slim "$ALT_PYTHON_SLIM" scan \
    build-dotnet-sdk "$BUILD_DOTNET_SDK" size \
    build-python-slim "$ALT_PYTHON_SLIM" size \
    build-uv "$BUILD_UV" size
}

# trivy_remote REF OUT: report JSON of the linux/amd64 variant of REF, read
# from the registry, with the options of trivy_image.
trivy_remote() {
  env -i PATH="$PATH" HOME="$TRIAL_DIR/home" trivy image --quiet --config '' \
    --cache-dir "$TRIAL_DIR/trivy-cache" --disable-telemetry --skip-version-check --skip-check-update \
    --ignorefile '' --scanners vuln --offline-scan --timeout 15m --exit-code 0 --format json \
    --output "$2" --image-src remote --platform linux/amd64 "$1"
}

# Columns of basevulns.tsv: label, run, seconds, the columns of vuln_line and
# of unique_line.
phase_bases() {
  local label ref what run report start end attempt
  while IFS=$'\t' read -r label ref what; do
    tsv bases.tsv "$label" "$ref" "$(compressed_size "$ref" amd64)" "$(compressed_size "$ref" arm64)"
    [ "$what" = scan ] || continue
    for run in $(seq 1 "$RUNS"); do
      report="$TRIAL_DIR/reports/base-$label-$run.json"
      start=$(now)
      attempt=1
      until trivy_remote "$ref" "$report" >>"$LOGS/trivy.log" 2>&1; do
        log "bases: trivy failed on $label (run $run, try $attempt)"
        [ "$attempt" -lt 3 ] || die "trivy failed on $label (run $run), see logs/trivy.log"
        attempt=$((attempt + 1))
        sleep 5
      done
      end=$(now)
      # shellcheck disable=SC2046 # one TSV line, split on tabs on purpose
      tsv basevulns.tsv "$label" "$run" "$(seconds_between "$start" "$end")" $(vuln_line "$report") $(unique_line "$report")
    done
  done <<EOF
$(sensitivity_images)
EOF
  tsv versions.tsv trivy_db_bases "$(db_stamp)"
  build_amd64
}

# build_amd64: each prototype built for linux/amd64 too (emulated on an arm64
# machine), to check that every locked package has a build for it. Nothing is
# run. Columns of amd64.tsv: option, result, size, architecture, seconds.
build_amd64() {
  local opt tag start end
  for opt in $OPTIONS; do
    tag="$IMAGE_REPO:$opt-amd64"
    BUILT_TAGS="$BUILT_TAGS $tag"
    start=$(now)
    if docker build --quiet --platform linux/amd64 --target runtime --tag "$tag" "$PROTOTYPES/$opt" \
      >"$LOGS/build-$opt-amd64.log" 2>&1; then
      end=$(now)
      tsv amd64.tsv "$opt" built "$(docker image inspect --format '{{.Size}}' "$tag")" \
        "$(docker image inspect --format '{{.Architecture}}' "$tag")" "$(seconds_between "$start" "$end")"
    else
      tsv amd64.tsv "$opt" failed - - -
    fi
  done
}

# --- Phase kind: cluster, fixtures, key pair and token ---------------------------

create_cluster() {
  kind create cluster --name "$CLUSTER" --image "$KIND_IMAGE" --kubeconfig "$KCFG" \
    --wait "${CLUSTER_TIMEOUT}s" >"$LOGS/kind-create.log" 2>&1 || {
    cat "$LOGS/kind-create.log" >&2
    die "kind create cluster failed"
  }
}

rand32() { { LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom || true; } | head -c 32; }

# make_secrets: db-auth and cache-auth in bench-fixtures, copied to bench-api.
# The values go from /dev/urandom through pipes only.
make_secrets() {
  printf 'apiVersion: v1\nkind: Secret\nmetadata:\n  name: db-auth\n  namespace: bench-fixtures\ntype: Opaque\nstringData:\n  username: bench\n  password: %s\n' "$(rand32)" |
    kube create -f - >/dev/null
  printf 'apiVersion: v1\nkind: Secret\nmetadata:\n  name: cache-auth\n  namespace: bench-fixtures\ntype: Opaque\nstringData:\n  password: %s\n' "$(rand32)" |
    kube create -f - >/dev/null
  local name
  for name in db-auth cache-auth; do
    kube --namespace bench-fixtures get secret "$name" -o json |
      jq 'del(.metadata.namespace, .metadata.uid, .metadata.resourceVersion, .metadata.creationTimestamp)' |
      kube --namespace bench-api create -f - >/dev/null
  done
}

b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }

# make_token: an RSA key pair drawn by openssl into TRIAL_DIR/keys, the public
# key as the ConfigMap auth-key of bench-api, and an RS256 token signed with
# the private key as the Secret load-token of bench-load. No kid: each
# prototype holds one key.
make_token() {
  local keys="$TRIAL_DIR/keys" issued header payload signing_input signature
  mkdir -p "$keys"
  openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out "$keys/private.pem" 2>>"$LOGS/openssl.log"
  openssl pkey -in "$keys/private.pem" -pubout -out "$keys/public.pem" 2>>"$LOGS/openssl.log"
  kube --namespace bench-api create configmap auth-key --from-file=public.pem="$keys/public.pem" >/dev/null
  issued="$(date +%s)"
  header='{"alg":"RS256","typ":"JWT"}'
  payload="$(jq -cn --arg iss "$TOKEN_ISSUER" --arg aud "$TOKEN_AUDIENCE" --arg sub "$TOKEN_SUBJECT" \
    --argjson iat "$issued" --argjson exp "$((issued + TOKEN_TTL))" \
    '{iss: $iss, aud: $aud, sub: $sub, iat: $iat, exp: $exp}')"
  signing_input="$(printf '%s' "$header" | b64url).$(printf '%s' "$payload" | b64url)"
  signature="$(printf '%s' "$signing_input" | openssl dgst -sha256 -sign "$keys/private.pem" -binary | b64url)"
  printf 'apiVersion: v1\nkind: Secret\nmetadata:\n  name: load-token\n  namespace: bench-load\ntype: Opaque\nstringData:\n  token: %s.%s\n' \
    "$signing_input" "$signature" | kube create -f - >/dev/null
  rm -f "$keys/private.pem"
  tsv versions.tsv token "iss=$TOKEN_ISSUER aud=$TOKEN_AUDIENCE sub=$TOKEN_SUBJECT iat=$issued ttl=$TOKEN_TTL"
}

load_images() {
  local opt
  for opt in $OPTIONS; do
    kind load docker-image "$IMAGE_REPO:$opt" --name "$CLUSTER" >>"$LOGS/kind-load.log" 2>&1 ||
      die "kind load failed for $opt, see logs/kind-load.log"
  done
}

start_fixtures() {
  kube apply -f "$MANIFESTS/namespaces" >/dev/null
  make_secrets
  make_token
  kube apply -f "$MANIFESTS/fixtures" >/dev/null
  kube --namespace bench-fixtures rollout status deployment/postgres --timeout="${FIXTURE_TIMEOUT}s" >/dev/null ||
    die "postgres is not ready within ${FIXTURE_TIMEOUT}s"
  kube --namespace bench-fixtures rollout status deployment/cache --timeout="${FIXTURE_TIMEOUT}s" >/dev/null ||
    die "the cache is not ready within ${FIXTURE_TIMEOUT}s"
}

# app_config OPT: the ConfigMap app-config of the option; each option has its
# own database (fixtures/postgres-init.yaml).
app_config() {
  kube --namespace bench-api create configmap app-config --dry-run=client -o yaml \
    --from-literal=DATABASE_HOST=postgres.bench-fixtures.svc.cluster.local \
    --from-literal=DATABASE_PORT=5432 \
    --from-literal="DATABASE_NAME=app_$1" \
    --from-literal=CACHE_HOST=cache.bench-fixtures.svc.cluster.local \
    --from-literal=CACHE_PORT=6379 \
    --from-literal="AUTH_ISSUER=$TOKEN_ISSUER" \
    --from-literal="AUTH_AUDIENCE=$TOKEN_AUDIENCE" \
    --from-literal=AUTH_PUBLIC_KEY_FILE=/run/config/auth/public.pem
}

# --- Phase kind: one run ------------------------------------------------------------

pod_ready() {
  kube --namespace bench-api get pods -l app.kubernetes.io/name=api -o json 2>/dev/null |
    jq -r '.items[0].status.conditions[]? | select(.type == "Ready") | .status' 2>/dev/null | grep -qx True
}

# api_get PATH: the body of GET PATH on the API, through the API server proxy
# (no Authorization header: the unauthenticated read of /api/notes).
api_get() {
  kube get --raw "/api/v1/namespaces/bench-api/services/api:80/proxy$1" 2>&1 | tr -d '\n'
}

restarts() {
  kube --namespace bench-api get pods -l app.kubernetes.io/name=api -o json |
    jq -r '.items[0].status.containerStatuses[0].restartCount'
}

# stats: "working set in Mio<TAB>CPU core-seconds<TAB>time of the CPU sample"
# of the container "api", from the kubelet Summary API.
stats() {
  kube get --raw "/api/v1/nodes/$NODE/proxy/stats/summary" |
    jq -r '.pods[] | select(.podRef.namespace == "bench-api") | .containers[] | select(.name == "api")
      | [(.memory.workingSetBytes / 1048576), (.cpu.usageCoreNanoSeconds / 1e9), .cpu.time] | @tsv'
}

memory_samples() {
  local opt=$1 run=$2 phase=$3 i
  for i in $(seq 1 "$SAMPLES"); do
    tsv memory.tsv "$opt" "$run" "$phase" "$i" "$(stats | cut -f1)"
    if [ "$i" -lt "$SAMPLES" ]; then sleep "$SAMPLE_GAP"; fi
  done
}

# fortio NAME ARG...: runs "fortio load ARG..." in a pod of bench-load, waits
# for its end, and writes its JSON report to reports/NAME.json.
fortio() {
  local name=$1 args deadline phase
  shift
  args="$(jq -cn '$ARGS.positional' --args -- load -quiet -json - "$@")"
  ARGS_JSON="$args" awk -v name="$name" '
    /ARGS_PLACEHOLDER/ { sub(/ARGS_PLACEHOLDER.*/, ""); print $0 ENVIRON["ARGS_JSON"]; next }
    { gsub(/NAME_PLACEHOLDER/, name); print }' "$MANIFESTS/load/pod.yaml" >"$TRIAL_DIR/manifests/$name.yaml"
  kube apply -f "$TRIAL_DIR/manifests/$name.yaml" >/dev/null
  deadline=$(($(date +%s) + LOAD_TIMEOUT))
  phase=""
  while [ "$(date +%s)" -lt "$deadline" ]; do
    phase="$(kube --namespace bench-load get pod "$name" -o jsonpath='{.status.phase}' 2>/dev/null || true)"
    case "$phase" in Succeeded | Failed) break ;; esac
    sleep 0.5
  done
  kube --namespace bench-load logs "$name" >"$LOGS/fortio-$name.log" 2>&1 || true
  # kubectl logs mixes stdout and stderr line by line: inside the JSON block,
  # keep only the lines of the pretty-printed JSON, which start with a space or
  # a brace; the text lines of stderr never do.
  awk '/^\{$/ { on = 1 } on && /^[ {}]/ { print } /^\}$/ { on = 0 }' "$LOGS/fortio-$name.log" >"$TRIAL_DIR/reports/$name.json"
  kube --namespace bench-load delete pod "$name" --wait=true --timeout=60s >/dev/null 2>&1 || true
  [ "$phase" = Succeeded ] && jq -e . "$TRIAL_DIR/reports/$name.json" >/dev/null 2>&1
}

# load_line FILE: calls, return codes, actual rate, p50, p99 and mean in ms.
load_line() {
  jq -r '
    def pct(p): ([.DurationHistogram.Percentiles[]? | select(.Percentile == p) | .Value][0] // null);
    [ .DurationHistogram.Count,
      (.RetCodes | to_entries | map("\(.key)=\(.value)") | join(",")),
      (.ActualQPS * 100 | round / 100),
      ((pct(50) // 0) * 1000000 | round / 1000),
      ((pct(99) // 0) * 1000000 | round / 1000),
      (.DurationHistogram.Avg * 1000000 | round / 1000) ]
    | @tsv' "$1"
}

record_load() {
  local opt=$1 run=$2 kind=$3 name=$4
  if jq -e .DurationHistogram "$TRIAL_DIR/reports/$name.json" >/dev/null 2>&1; then
    # shellcheck disable=SC2046 # one TSV line, split on tabs on purpose
    tsv load.tsv "$opt" "$run" "$kind" $(load_line "$TRIAL_DIR/reports/$name.json")
  else
    tsv load.tsv "$opt" "$run" "$kind" failed - - - - -
  fi
}

# run_api OPT RUN: RUN 0 is the warm-up (the node unpacks the image on first
# use, the schema is created): it is recorded, and the summary leaves it out.
run_api() {
  local opt=$1 run=$2 manifest t0 t1 deadline ready_s healthz readyz noauth cpu0 cpu1 tag
  tag="$opt-$run"
  manifest="$TRIAL_DIR/manifests/api-$opt"
  mkdir -p "$manifest"
  sed -e "s|IMAGE_PLACEHOLDER|$IMAGE_REPO:$opt|" -e "s|UID_PLACEHOLDER|$(option_uid "$opt")|g" \
    "$MANIFESTS/api/deployment.yaml" >"$manifest/deployment.yaml"
  cp "$MANIFESTS/api/service.yaml" "$manifest/"
  app_config "$opt" >"$manifest/configmap.yaml"
  kube apply -f "$manifest/configmap.yaml" >/dev/null
  check_power "$tag"
  t0=$(now)
  kube apply -f "$manifest/deployment.yaml" -f "$manifest/service.yaml" >/dev/null
  deadline=$(($(date +%s) + READY_TIMEOUT))
  t1=""
  while [ "$(date +%s)" -lt "$deadline" ]; do
    if pod_ready; then
      t1=$(now)
      break
    fi
    sleep 0.2
  done
  if [ -z "$t1" ]; then
    kube --namespace bench-api describe pods >"$LOGS/api-$tag.describe" 2>&1 || true
    kube --namespace bench-api logs deployment/api >"$LOGS/api-$tag.log" 2>&1 || true
    tsv runs.tsv "$opt" "$run" timeout - - - - - -
  else
    ready_s="$(seconds_between "$t0" "$t1")"
    healthz="$(api_get /api/healthz)" || healthz="error: $healthz"
    readyz="$(api_get /api/readyz)" || readyz="error: $readyz"
    # kubectl reads an answer 401 of the proxied API as its own: "You must be
    # logged in to the server (the server has asked for the client to provide
    # credentials)". Any other answer is kept as it came.
    noauth="$(api_get /api/notes)" || true
    case "$noauth" in *"provide credentials"* | *Unauthorized*) noauth=401 ;; esac
    fortio "seed-$tag" -n "$SEED_NOTES" -c 1 -qps 0 -content-type application/json \
      -payload '{"body":"note written by BENCH-018"}' -H "$AUTH_HEADER" "$API_URL" ||
      log "fortio seed failed for $tag"
    record_load "$opt" "$run" seed "seed-$tag"
    sleep "$IDLE_WAIT"
    memory_samples "$opt" "$run" rest
    cpu0="$(stats)"
    fortio "load-$tag" -n "$LOAD_CALLS" -c "$LOAD_CONNECTIONS" -qps "$LOAD_QPS" -uniform -nocatchup -r 0.0001 \
      -H "$AUTH_HEADER" "$API_URL" || log "fortio load failed for $tag"
    record_load "$opt" "$run" fixed "load-$tag"
    sleep "$AFTER_LOAD_WAIT"
    memory_samples "$opt" "$run" after
    sleep "$CPU_SETTLE"
    cpu1="$(stats)"
    tsv cpu.tsv "$opt" "$run" "$(printf '%s' "$cpu0" | cut -f2)" "$(printf '%s' "$cpu0" | cut -f3)" \
      "$(printf '%s' "$cpu1" | cut -f2)" "$(printf '%s' "$cpu1" | cut -f3)" \
      "$(awk -v a="$(printf '%s' "$cpu0" | cut -f2)" -v b="$(printf '%s' "$cpu1" | cut -f2)" 'BEGIN { printf "%.3f", b - a }')"
    fortio "max-$tag" -t "$MAX_DURATION" -c "$LOAD_CONNECTIONS" -qps 0 -r 0.0001 \
      -H "$AUTH_HEADER" "$API_URL" || log "fortio max failed for $tag"
    record_load "$opt" "$run" max "max-$tag"
    kube --namespace bench-api logs deployment/api >"$LOGS/api-$tag.log" 2>&1 || true
    tsv runs.tsv "$opt" "$run" "$ready_s" "$healthz" "$readyz" "$noauth" "$(restarts)"
  fi
  kube delete -f "$manifest/deployment.yaml" --wait=true --timeout=120s >/dev/null 2>&1 || true
  sleep "$PAUSE_BETWEEN_RUNS"
}

phase_kind() {
  local run opt
  if [ -z "$(docker network ls --filter name='^kind$' --format '{{.Name}}')" ]; then KIND_NETWORK_EXISTED=0; fi
  check_power start
  if ! has_phase static; then
    for opt in $OPTIONS; do build_option "$opt"; done
  fi
  log "kind: creating the cluster"
  create_cluster
  load_images
  start_fixtures
  for run in $(seq 0 "$RUNS"); do
    for opt in $OPTIONS; do
      log "kind: run $run, option $opt"
      run_api "$opt" "$run"
    done
  done
}

# --- Summary ----------------------------------------------------------------------

summary_line() {
  tsv summary.tsv "$1" "$2" "$(printf '%s\n' "$3" | grep -c . || true)" "$(printf '%s\n' "$3" | grep . | median_range)"
}

# Columns: runs.tsv opt run ready_s ...; memory.tsv opt run phase i mib;
# cpu.tsv opt run cpu0 t0 cpu1 t1 delta; load.tsv opt run kind calls codes qps
# p50 p99 avg; vulns.tsv opt run s crit high med low unk total fixed os lang.
summarize() {
  local opt pair
  for opt in $OPTIONS; do
    if [ -f "$TRIAL_DIR/runs.tsv" ]; then
      summary_line "$opt" ready_s "$(awk -F'\t' -v o="$opt" '$1 == o && $2 > 0 && $3 != "timeout" { print $3 }' "$TRIAL_DIR/runs.tsv")"
    fi
    if [ -f "$TRIAL_DIR/memory.tsv" ]; then
      summary_line "$opt" memory_rest_mib "$(awk -F'\t' -v o="$opt" '$1 == o && $2 > 0 && $3 == "rest" { print $5 }' "$TRIAL_DIR/memory.tsv")"
      summary_line "$opt" memory_after_mib "$(awk -F'\t' -v o="$opt" '$1 == o && $2 > 0 && $3 == "after" { print $5 }' "$TRIAL_DIR/memory.tsv")"
    fi
    if [ -f "$TRIAL_DIR/cpu.tsv" ]; then
      summary_line "$opt" cpu_load_s "$(awk -F'\t' -v o="$opt" '$1 == o && $2 > 0 { print $7 }' "$TRIAL_DIR/cpu.tsv")"
    fi
    if [ -f "$TRIAL_DIR/load.tsv" ]; then
      for pair in fixed:p50_ms:7 fixed:p99_ms:8 fixed:qps:6 max:qps:6 max:p50_ms:7 max:p99_ms:8; do
        summary_line "$opt" "${pair%%:*}_$(printf '%s' "$pair" | cut -d: -f2)" \
          "$(awk -F'\t' -v o="$opt" -v k="${pair%%:*}" -v c="${pair##*:}" '$1 == o && $2 > 0 && $3 == k && $4 != "failed" { print $c }' "$TRIAL_DIR/load.tsv")"
      done
    fi
    if [ -f "$TRIAL_DIR/vulns.tsv" ]; then
      for pair in critical:4 high:5 medium:6 low:7 total:9 fixed:10 os_findings:11 lang_findings:12; do
        summary_line "$opt" "${pair%%:*}" "$(awk -F'\t' -v o="$opt" -v c="${pair##*:}" '$1 == o { print $c }' "$TRIAL_DIR/vulns.tsv")"
      done
    fi
  done
}

main() {
  if [ "${1:-}" != "" ]; then
    TRIAL_DIR="$1"
    if [ -e "$TRIAL_DIR" ] && [ -n "$(ls -A "$TRIAL_DIR" 2>/dev/null)" ]; then
      die "$TRIAL_DIR exists and is not empty"
    fi
    mkdir -p "$TRIAL_DIR"
  else
    TRIAL_DIR="$(mktemp -d)"
  fi
  TRIAL_DIR="$(CDPATH='' cd -- "$TRIAL_DIR" && pwd -P)"
  LOGS="$TRIAL_DIR/logs"
  KCFG="$TRIAL_DIR/kubeconfig"
  mkdir -p "$LOGS" "$TRIAL_DIR/rootfs" "$TRIAL_DIR/reports" "$TRIAL_DIR/manifests" "$TRIAL_DIR/home"
  check_tools
  find_engine
  local opt
  for opt in $OPTIONS; do check_option "$opt"; done
  record_versions
  acquire_lock
  trap cleanup EXIT INT TERM
  if has_phase static; then check_power static; phase_static; fi
  if has_phase base; then phase_base; fi
  if has_phase bases; then phase_bases; fi
  if has_phase kind; then phase_kind; fi
  summarize
  tsv versions.tsv finished "$(utc_now)"
}

main "$@"
