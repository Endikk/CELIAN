#!/usr/bin/env bash
# BENCH-016: runtime image of the API of the golden repo.
# The API is built from golden/saas-b2b/src/Api/Dockerfile, the stage
# "runtime", the way local/scripts/app.sh does (docker build --target runtime),
# once per option. Only the FROM line of that stage changes: the script writes a
# copy of the Dockerfile with the base image of the option, and builds from the
# same context. Options (all aspnet 10.0.15, pinned by digest below):
#   u0  Ubuntu 24.04 "noble", the digest of the repo today (option A)
#   u1  Ubuntu 24.04 "noble", the digest the tag 10.0.15 has today
#   c   noble-chiseled (option B)
#   cx  noble-chiseled-extra: ICU and tzdata (option C)
#   az3 azurelinux3.0-distroless (option D)
#   cc  noble-chiseled-composite   } measured for the sensitivity
#   rc  resolute-chiseled (26.04)  } analysis, not scored
#   az4 azurelinux4.0-distroless   }
# Phases (PHASES, default "static base kind"):
#   static  per option: build, size, contents of the root file system (from a
#           tar export, nothing is run), Trivy on the built image three times
#           (vulnerabilities), SBOM (components), image configuration;
#   base    per option: compressed size per architecture read at the registry,
#           and Trivy on the bare base image for linux/amd64, three times;
#   kind    one kind cluster, Postgres and a cache as fixtures, then per option
#           and per run: the API (restricted profile, read-only root file
#           system, emptyDir on /tmp, UID 1654) from kubectl apply to Ready on
#           /api/readyz (which needs the database and the cache), /api/healthz
#           and /api/readyz read through the API server, restarts, memory at
#           rest from the kubelet Summary API.
# Usage: tests/bench/bench-016-image.sh [TRIAL_DIR]
#   TRIAL_DIR, if given, must be missing or empty (default: a new mktemp -d).
#   Environment:
#     OPTIONS="u0 u1 c cx az3 cc rc az4"   options, in order
#     PHASES="static base kind"
#     ALLOW_BATTERY=0   1 lets the script run on battery (not on AC power is
#                       refused by default), while the charge stays at or
#                       above MIN_BATTERY (default 25) percent
#     RUNS=3            runs per option and per measure
#     IDLE_WAIT=20      seconds between "ready" and the first memory sample
#     BENCH_LOCK=DIR    optional lock directory shared with other benchmarks:
#                       created with mkdir right after the start-up checks
#                       (exit code 75 if it exists), removed by the EXIT trap
#                       only if this run created it
#   Results (TSV) in TRIAL_DIR: versions.tsv, pins.tsv, images.tsv,
#   contents.tsv, vulns.tsv, sbom.tsv, base.tsv, registry.tsv, runs.tsv,
#   memory.tsv, power.tsv, summary.tsv; command output in TRIAL_DIR/logs/.
# Needs: bash >= 3.2, docker with buildx, trivy 0.76.2, kind 0.33.0, kubectl, jq,
#   tar, awk. gdate for the clock when present.
#
# Safety:
#   - the cluster is named celian-bench-016; the script refuses to start if it
#     exists. Its EXIT trap is set after the start-up checks and deletes only
#     that cluster, the images this script built, and the Trivy cache of the
#     trial;
#   - umask 077; KUBECONFIG is a file of TRIAL_DIR: ~/.kube is not touched;
#   - the Secrets of the fixtures come from /dev/urandom through a pipe to
#     kubectl: no password in a file, a variable or an argument of the host;
#   - no docker run, exec, cp, create, start or stop in this script. Docker
#     builds, tags, removes the images it built, and reads (inspect, save of
#     nothing, stats, buildx imagetools). The node of kind is started by
#     "kind create cluster" (docker run --privileged inside kind) and removed by
#     "kind delete cluster";
#   - no curl, wget, python, node or perl.
set -euo pipefail
umask 077

# --- Pinned versions ---------------------------------------------------------

readonly TRIVY_VERSION="0.76.2"
readonly KIND_VERSION="v0.33.0"
readonly KIND_IMAGE="kindest/node:v1.36.4@sha256:099e049362a1526b2db71494e1947aae99bd16290d7c895f2b7ea312e3cbfaed"
readonly ASPNET_REPO="mcr.microsoft.com/dotnet/aspnet"

# option_tag OPT, option_digest OPT: tag and digest of the index. Digests read
# on 2026-12-01 with docker buildx imagetools inspect; u0 is the one that
# golden/saas-b2b/src/Api/Dockerfile pins.
option_tag() {
  case $1 in
    u0 | u1) echo "10.0.15" ;;
    c) echo "10.0.15-noble-chiseled" ;;
    cx) echo "10.0.15-noble-chiseled-extra" ;;
    az3) echo "10.0.15-azurelinux3.0-distroless" ;;
    cc) echo "10.0.15-noble-chiseled-composite" ;;
    rc) echo "10.0.15-resolute-chiseled" ;;
    az4) echo "10.0.15-azurelinux4.0-distroless" ;;
    *) return 1 ;;
  esac
}

option_digest() {
  case $1 in
    u0) echo "sha256:12b1135f5f8b3c0a214f2a680ff2033dff4f684f445d6c697d9524ceeb303586" ;;
    u1) echo "sha256:aac50ceef10391e78a899e3d2ccd00bbafa2dcb56ccf4586cbccf00edb84fc21" ;;
    c) echo "sha256:bcdfe6b8e923ad3d05f01dfa805ab97c99d742823ce030856002a6db38122712" ;;
    cx) echo "sha256:c8dd08a50d8ffd19bd8da72edee05a7ac15b486a5b1869cf46fdb370bf1fbc76" ;;
    az3) echo "sha256:74beeeaa6c913d19fde119911ba2fc0ffb183752cea28bf3b106d53de8c91ade" ;;
    cc) echo "sha256:56b3acde7a00adf79205b7561bb43d23c90cc7b2e93fde18c32e231c893dbcba" ;;
    rc) echo "sha256:d70c784fef20c2427f9620d75a0951b4b73e0c48dcef03ab25d34929a175b394" ;;
    az4) echo "sha256:d703b0b4351465b6dd2751b03c7575585bee32ce91f9f8e67392f5c07afcf2a1" ;;
    *) return 1 ;;
  esac
}

option_ref() { echo "$ASPNET_REPO:$(option_tag "$1")@$(option_digest "$1")"; }

readonly CLUSTER="celian-bench-016"
readonly NODE="$CLUSTER-control-plane"
readonly IMAGE_REPO="celian-bench-016/api"
readonly SAMPLES=3
readonly SAMPLE_GAP=5
readonly PAUSE_BETWEEN_RUNS=5
readonly CLUSTER_TIMEOUT=300
readonly FIXTURE_TIMEOUT=300
readonly READY_TIMEOUT=120

OPTIONS="${OPTIONS:-u0 u1 c cx az3 cc rc az4}"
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
readonly SRC_CONTEXT="$ROOT/golden/saas-b2b/src"
readonly SRC_DOCKERFILE="$SRC_CONTEXT/Api/Dockerfile"
readonly MANIFESTS="$ROOT/tests/bench/bench-016"

TRIAL_DIR=""
LOGS=""
KCFG=""
LOCK_HELD=0
KIND_NETWORK_EXISTED=1
ENGINE_HOST=""
BUILT_TAGS=""

# --- Helpers -----------------------------------------------------------------

log() { printf '[bench-016 %s] %s\n' "$(date -u +%H:%M:%S)" "$*" >&2; }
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

# --- Start-up checks ---------------------------------------------------------

check_tools() {
  local tool
  for tool in docker trivy jq tar awk shasum; do
    command -v "$tool" >/dev/null 2>&1 || die "$tool is not installed"
  done
  [ "$(trivy --version | awk 'NR == 1 { print $2 }')" = "$TRIVY_VERSION" ] ||
    die "trivy $TRIVY_VERSION is required (the version of the repo)"
  docker buildx version >/dev/null 2>&1 || die "docker buildx is missing"
  if has_phase kind; then
    command -v kind >/dev/null 2>&1 || die "kind is not installed"
    command -v kubectl >/dev/null 2>&1 || die "kubectl is not installed"
    [ "$(kind version | awk '{ print $2 }')" = "$KIND_VERSION" ] || die "kind $KIND_VERSION is required"
    if kind get clusters 2>/dev/null | grep -qx "$CLUSTER"; then
      die "the cluster $CLUSTER exists already: remove it first"
    fi
  fi
}

# check_pin OPT: the digest exists at the registry, and the tag still names it.
check_pin() {
  local opt=$1 ref found
  ref="$ASPNET_REPO@$(option_digest "$opt")"
  docker buildx imagetools inspect "$ref" >/dev/null 2>&1 || die "$ref does not exist at the registry"
  found="$(docker buildx imagetools inspect "$ASPNET_REPO:$(option_tag "$opt")" 2>/dev/null | awk '/^Digest:/ && !seen { print $2; seen = 1 }')"
  if [ "$found" = "$(option_digest "$opt")" ]; then
    tsv pins.tsv "$opt" "$(option_tag "$opt")" "$(option_digest "$opt")" tag-matches
  else
    tsv pins.tsv "$opt" "$(option_tag "$opt")" "$(option_digest "$opt")" "tag-moved-to ${found:-unknown}"
  fi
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
  tsv versions.tsv trivy "$(trivy --version | awk 'NR == 1 { print $2 }')"
  tsv versions.tsv clock "$CLOCK"
  if has_phase kind; then
    tsv versions.tsv kind "$(kind version | awk '{ print $2 }')"
    tsv versions.tsv kubectl "$(kubectl version --client -o json 2>/dev/null | jq -r '.clientVersion.gitVersion')"
    tsv versions.tsv kind_node "$KIND_IMAGE"
  fi
  if grep -q -F "$(option_digest u0)" "$SRC_DOCKERFILE"; then
    tsv versions.tsv dockerfile_pin_is_u0 yes
  else
    tsv versions.tsv dockerfile_pin_is_u0 no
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
  printf 'BENCH-016 %s\n' "$(utc_now)" >"$BENCH_LOCK/owner"
}

release_lock() {
  if [ "$LOCK_HELD" = 1 ]; then
    rm -f "$BENCH_LOCK/owner"
    rmdir "$BENCH_LOCK" 2>/dev/null || log "lock $BENCH_LOCK not empty, left in place"
    LOCK_HELD=0
  fi
}

# On macOS, record the power source; refuse a start on battery.
power_state() {
  command -v pmset >/dev/null 2>&1 || {
    echo "n/a"
    return 0
  }
  pmset -g ps | awk 'NR == 1 { sub(/^Now drawing from /, ""); gsub(/\047/, ""); print }'
}

# Charge in percent, empty when unknown.
battery_percent() {
  command -v pmset >/dev/null 2>&1 || return 0
  pmset -g batt | grep -o '[0-9][0-9]*%' | sed -n 1p | tr -d '%'
}

# Refuses to go on off AC power, unless ALLOW_BATTERY=1 and the charge is at
# least MIN_BATTERY percent. Every check is recorded in power.tsv, and a run
# on battery is visible there.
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
  rm -rf "${TRIAL_DIR:?}/trivy-cache" "${TRIAL_DIR:?}/home"
  rm -f "${TRIAL_DIR:?}"/rootfs/*.tar
  release_lock
  log "results in $TRIAL_DIR"
  exit "$rc"
}

# --- Phase static ----------------------------------------------------------------

# write_dockerfile OPT: the Dockerfile of the repo with the base image of the
# runtime stage replaced; exactly one FROM line changes.
write_dockerfile() {
  local opt=$1 out="$TRIAL_DIR/dockerfiles/Dockerfile.$1"
  grep -c '^FROM mcr\.microsoft\.com/dotnet/aspnet:[^ ]* AS runtime$' "$SRC_DOCKERFILE" | grep -qx 1 ||
    die "$SRC_DOCKERFILE has not exactly one aspnet FROM line for the stage runtime"
  sed "s|^FROM mcr\\.microsoft\\.com/dotnet/aspnet:[^ ]* AS runtime\$|FROM $(option_ref "$opt") AS runtime|" "$SRC_DOCKERFILE" >"$out"
  grep -q -F "FROM $(option_ref "$opt") AS runtime" "$out" || die "the FROM line of $opt was not written"
  printf '%s' "$out"
}

build_option() {
  local opt=$1 dockerfile tag start end
  dockerfile="$(write_dockerfile "$opt")"
  tag="$IMAGE_REPO:$opt"
  BUILT_TAGS="$BUILT_TAGS $tag"
  start=$(now)
  docker build --quiet --target runtime --tag "$tag" --file "$dockerfile" "$SRC_CONTEXT" \
    >"$LOGS/build-$opt.log" 2>&1 || {
    cat "$LOGS/build-$opt.log" >&2
    die "the image $opt was not built"
  }
  end=$(now)
  tsv images.tsv "$opt" "$(option_tag "$opt")" "$(docker image inspect --format '{{.Id}}' "$tag")" \
    "$(docker image inspect --format '{{.Size}}' "$tag")" "$(docker image inspect --format '{{.Architecture}}' "$tag")" \
    "$(docker image inspect --format '{{.Config.User}}' "$tag")" \
    "$(docker image inspect --format '{{range .Config.Env}}{{println .}}{{end}}' "$tag" | grep -c '^DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=true$' || true)" \
    "$(docker image inspect --format '{{json .Config.Entrypoint}}' "$tag")" "$(seconds_between "$start" "$end")"
}

# contents OPT: what the root file system of the built image holds, from a tar
# export of the stage runtime (nothing is run).
contents_option() {
  local opt=$1 dockerfile tarfile list sh pm zone icu files app
  dockerfile="$TRIAL_DIR/dockerfiles/Dockerfile.$opt"
  tarfile="$TRIAL_DIR/rootfs/$opt.tar"
  list="$TRIAL_DIR/rootfs/$opt.txt"
  docker build --quiet --target runtime --output "type=tar,dest=$tarfile" --file "$dockerfile" "$SRC_CONTEXT" \
    >"$LOGS/export-$opt.log" 2>&1 || die "the root file system of $opt was not exported"
  tar -tvf "$tarfile" >"$list"
  sh="$(grep -c -E ' (\./)?(usr/)?bin/(sh|bash|dash|ash)( ->.*)?$' "$list" || true)"
  pm="$(grep -c -E ' (\./)?usr/bin/(apt|apt-get|dpkg|tdnf|rpm)( ->.*)?$' "$list" || true)"
  zone="$(grep -c -E ' (\./)?usr/share/zoneinfo/' "$list" || true)"
  icu="$(grep -c -E ' (\./)?.*libicu(uc|i18n|data)\.so' "$list" || true)"
  files="$(grep -c -v '^d' "$list" || true)"
  app="$(awk '$9 ~ /^(\.\/)?app\// && $1 !~ /^d/ { s += $5 } END { print s + 0 }' "$list")"
  tsv contents.tsv "$opt" "$sh" "$pm" "$zone" "$icu" "$files" "$app"
  rm -f "$tarfile"
}

# trivy_image REF OUT [remote PLATFORM]: report JSON of REF, from the engine or
# from the registry. Options of the repo (tests/scan/scan-images.sh), plus
# --skip-check-update; the cache of the trial keeps the database between runs.
trivy_image() {
  local ref=$1 out=$2 source="${3:-docker}" platform="${4:-}"
  set -- image --quiet --config '' --cache-dir "$TRIAL_DIR/trivy-cache" \
    --disable-telemetry --skip-version-check --skip-check-update --ignorefile '' \
    --scanners vuln --offline-scan --timeout 15m --exit-code 0 --format json --output "$out"
  if [ "$source" = remote ]; then
    set -- "$@" --image-src remote --platform "$platform"
  else
    set -- "$@" --image-src docker
  fi
  env -i PATH="$PATH" HOME="$TRIAL_DIR/home" DOCKER_HOST="$ENGINE_HOST" trivy "$@" "$ref"
}

trivy_sbom() {
  env -i PATH="$PATH" HOME="$TRIAL_DIR/home" DOCKER_HOST="$ENGINE_HOST" trivy image --quiet --config '' \
    --cache-dir "$TRIAL_DIR/trivy-cache" --disable-telemetry --skip-version-check --skip-check-update \
    --ignorefile '' --timeout 15m --image-src docker --format cyclonedx --output "$2" "$1"
}

# vuln_line FILE: severities, totals, fixed, OS findings, detected OS, platform.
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
        ((.Metadata.OS.Family // "none") + " " + (.Metadata.OS.Name // "none")),
        ((.Metadata.ImageConfig.os // "?") + "/" + (.Metadata.ImageConfig.architecture // "?")) ]
    | @tsv' "$1"
}

sbom_line() {
  jq -r '
    [ (.components | length),
      ([.components[] | select((.purl // "") | startswith("pkg:deb"))] | length),
      ([.components[] | select((.purl // "") | startswith("pkg:rpm"))] | length),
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
      report="$TRIAL_DIR/reports/$opt-$run.json"
      start=$(now)
      trivy_image "$IMAGE_REPO:$opt" "$report" >>"$LOGS/trivy.log" 2>&1 || die "trivy failed on $opt (run $run), see logs/trivy.log"
      end=$(now)
      # shellcheck disable=SC2046 # one TSV line, split on tabs on purpose
      tsv vulns.tsv "$opt" "$run" "$(seconds_between "$start" "$end")" $(vuln_line "$report")
    done
    trivy_sbom "$IMAGE_REPO:$opt" "$TRIAL_DIR/reports/$opt.cdx.json" >>"$LOGS/trivy.log" 2>&1 || die "trivy sbom failed on $opt"
    # shellcheck disable=SC2046
    tsv sbom.tsv "$opt" $(sbom_line "$TRIAL_DIR/reports/$opt.cdx.json")
  done
  tsv versions.tsv trivy_db "$(db_stamp)"
}

# --- Phase base ------------------------------------------------------------------

# compressed_size REF ARCH: sum of the layer sizes and the config size of the
# variant of the index REF for linux/ARCH, read at the registry, no pull.
compressed_size() {
  local index manifest_digest
  index="$(docker buildx imagetools inspect --raw "$1")"
  manifest_digest="$(printf '%s' "$index" | jq -r --arg a "$2" '.manifests[] | select(.platform.os == "linux" and .platform.architecture == $a) | .digest' | sed -n 1p)"
  [ -n "$manifest_digest" ] || {
    echo "-"
    return 0
  }
  docker buildx imagetools inspect --raw "$ASPNET_REPO@$manifest_digest" |
    jq -r '[.layers[].size] | add'
}

phase_base() {
  local opt run report start end attempt
  for opt in $OPTIONS; do
    tsv registry.tsv "$opt" "$(compressed_size "$ASPNET_REPO@$(option_digest "$opt")" amd64)" \
      "$(compressed_size "$ASPNET_REPO@$(option_digest "$opt")" arm64)"
    for run in $(seq 1 "$RUNS"); do
      report="$TRIAL_DIR/reports/base-$opt-$run.json"
      start=$(now)
      # The layers come from the CDN of mcr.microsoft.com, which cancels an
      # HTTP/2 stream now and then: three tries, the failures stay in the log.
      attempt=1
      until trivy_image "$ASPNET_REPO@$(option_digest "$opt")" "$report" remote linux/amd64 >>"$LOGS/trivy.log" 2>&1; do
        log "base: trivy failed on $opt (run $run, try $attempt)"
        [ "$attempt" -lt 3 ] || die "trivy failed on the base image of $opt (run $run), see logs/trivy.log"
        attempt=$((attempt + 1))
        sleep 5
      done
      end=$(now)
      # shellcheck disable=SC2046
      tsv base.tsv "$opt" "$run" "$(seconds_between "$start" "$end")" $(vuln_line "$report")
    done
  done
}

# --- Phase kind --------------------------------------------------------------------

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
  kube apply -f "$MANIFESTS/fixtures" >/dev/null
  kube --namespace bench-fixtures rollout status deployment/postgres --timeout="${FIXTURE_TIMEOUT}s" >/dev/null ||
    die "postgres is not ready within ${FIXTURE_TIMEOUT}s"
  kube --namespace bench-fixtures rollout status deployment/cache --timeout="${FIXTURE_TIMEOUT}s" >/dev/null ||
    die "the cache is not ready within ${FIXTURE_TIMEOUT}s"
}

# pod_ready: prints true when the API pod is Ready.
pod_ready() {
  kube --namespace bench-api get pods -l app.kubernetes.io/name=api -o json 2>/dev/null |
    jq -r '.items[0].status.conditions[]? | select(.type == "Ready") | .status' 2>/dev/null | grep -qx True
}

# api_get PATH: the body of GET PATH on the API, through the API server proxy.
api_get() {
  kube get --raw "/api/v1/namespaces/bench-api/services/api:80/proxy$1" 2>&1 | tr -d '\n'
}

# memory_mib: working set of the container "api", in Mio, from the kubelet
# Summary API.
memory_mib() {
  kube get --raw "/api/v1/nodes/$NODE/proxy/stats/summary" |
    jq -r '.pods[] | select(.podRef.namespace == "bench-api") | .containers[] | select(.name == "api") | .memory.workingSetBytes / 1048576'
}

# run_api OPT RUN: RUN 0 is the warm-up (the node unpacks the image on first
# use): it is recorded in runs.tsv, takes no memory sample, and the summary
# leaves it out.
run_api() {
  local opt=$1 run=$2 manifest t0 t1 deadline healthz readyz restarts i m ready_s
  manifest="$TRIAL_DIR/manifests/api-$opt"
  mkdir -p "$manifest"
  sed "s|IMAGE_PLACEHOLDER|$IMAGE_REPO:$opt|" "$MANIFESTS/api/deployment.yaml" >"$manifest/deployment.yaml"
  cp "$MANIFESTS/api/configmap.yaml" "$MANIFESTS/api/service.yaml" "$manifest/"
  check_power "$opt-$run"
  t0=$(now)
  kube apply -f "$manifest" >/dev/null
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
    kube --namespace bench-api describe pods >"$LOGS/api-$opt-$run.describe" 2>&1 || true
    kube --namespace bench-api logs deployment/api >"$LOGS/api-$opt-$run.log" 2>&1 || true
    tsv runs.tsv "$opt" "$run" timeout - - - -
  else
    ready_s="$(seconds_between "$t0" "$t1")"
    healthz="$(api_get /api/healthz)" || healthz="error: $healthz"
    readyz="$(api_get /api/readyz)" || readyz="error: $readyz"
    restarts="$(kube --namespace bench-api get pods -l app.kubernetes.io/name=api -o json | jq -r '.items[0].status.containerStatuses[0].restartCount')"
    tsv runs.tsv "$opt" "$run" "$ready_s" "$healthz" "$readyz" "$restarts"
    if [ "$run" -gt 0 ]; then
      sleep "$IDLE_WAIT"
      for i in $(seq 1 "$SAMPLES"); do
        m="$(memory_mib)"
        tsv memory.tsv "$opt" "$run" "$i" "$m"
        if [ "$i" -lt "$SAMPLES" ]; then sleep "$SAMPLE_GAP"; fi
      done
    fi
  fi
  kube delete -f "$manifest" --wait=true --timeout=120s >/dev/null 2>&1 || true
  sleep "$PAUSE_BETWEEN_RUNS"
}

phase_kind() {
  local run opt
  if [ -z "$(docker network ls --filter name='^kind$' --format '{{.Name}}')" ]; then KIND_NETWORK_EXISTED=0; fi
  check_power start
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

# summary_line OPT NAME VALUES: count, median and range of the values.
summary_line() {
  tsv summary.tsv "$1" "$2" "$(printf '%s\n' "$3" | grep -c . || true)" "$(printf '%s\n' "$3" | grep . | median_range)"
}

# Columns of vulns.tsv: option, run, seconds, then critical, high, medium, low,
# unknown, total, fixed, findings on OS packages.
summarize() {
  local opt pair
  for opt in $OPTIONS; do
    if [ -f "$TRIAL_DIR/runs.tsv" ]; then
      summary_line "$opt" ready_s "$(awk -F'\t' -v o="$opt" '$1 == o && $2 > 0 && $3 != "timeout" { print $3 }' "$TRIAL_DIR/runs.tsv")"
    fi
    if [ -f "$TRIAL_DIR/memory.tsv" ]; then
      summary_line "$opt" memory_mib "$(awk -F'\t' -v o="$opt" '$1 == o { print $4 }' "$TRIAL_DIR/memory.tsv")"
    fi
    if [ -f "$TRIAL_DIR/vulns.tsv" ]; then
      for pair in critical:4 high:5 medium:6 low:7 unknown:8 total:9 fixed:10 os_findings:11 scan_s:3; do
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
  mkdir -p "$LOGS" "$TRIAL_DIR/dockerfiles" "$TRIAL_DIR/rootfs" "$TRIAL_DIR/reports" "$TRIAL_DIR/manifests" "$TRIAL_DIR/home"
  check_tools
  find_engine
  record_versions
  local opt
  for opt in $OPTIONS; do
    option_tag "$opt" >/dev/null || die "unknown option: $opt"
    check_pin "$opt"
  done
  acquire_lock
  trap cleanup EXIT INT TERM
  if has_phase static; then check_power static; phase_static; fi
  if has_phase base; then check_power base; phase_base; fi
  if has_phase kind; then phase_kind; fi
  summarize
  tsv versions.tsv finished "$(utc_now)"
}

main "$@"
