# shellcheck shell=bash
# shellcheck disable=SC2034 # the IMAGES_ values are read by the scripts that source this file
# Shared helpers of the image checks E25 and E26 and of `task test:images`
# (spec 001, T120 and T122; research RS-24). Sourced, never run on its own.
#
# The names below are what task up creates, written here on purpose, apart
# from local/scripts/lib/local-env.sh: a change of name there must break a
# check, not move it along. The same reason as local/tests/e2e/lib/e2e.sh.

IMAGES_ROOT="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../../.." && pwd)"
IMAGES_CLUSTER="saas-b2b"
IMAGES_CONTEXT="kind-$IMAGES_CLUSTER"
IMAGES_KUBECONFIG="${HOME:?}/.kube/kind-$IMAGES_CLUSTER"
# The label that kind puts on each node container, and the one of the mirror
# container (local/scripts/lib/local-env.sh): the containers of the project on
# the engine. Any other container of the machine is not the project's.
IMAGES_NODE_LABEL="io.x-k8s.kind.cluster=$IMAGES_CLUSTER"
IMAGES_MIRROR_LABEL="invalid.saas-b2b.role=registry-mirror"
# The host of the images that task up builds (research RS-07).
IMAGES_BUILT_HOST="saas-b2b.invalid"

IMAGES_FAILURES=0

images_fail() {
  IMAGES_FAILURES=$((IMAGES_FAILURES + 1))
  printf 'FAIL: %s\n' "$1"
}

images_finish() {
  if [ "$IMAGES_FAILURES" -gt 0 ]; then
    printf '%s failure(s).\n' "$IMAGES_FAILURES"
    exit 1
  fi
  printf 'passed.\n'
}

# images_kube ARG...: kubectl on the cluster of the project, through its
# kubeconfig and its context (S19).
images_kube() {
  kubectl --kubeconfig "$IMAGES_KUBECONFIG" --context "$IMAGES_CONTEXT" "$@"
}

# images_profile: the profile under test, lite or standard. PROFILE of the
# environment when set, else the one that task up retains.
images_profile() {
  local profile="${PROFILE:-}"
  if [ -z "$profile" ]; then
    profile="$(bash "$IMAGES_ROOT/local/scripts/preflight.sh" profile)" || return 1
  fi
  case "$profile" in
    lite | standard) printf '%s\n' "$profile" ;;
    *)
      printf '"%s" is not a profile: lite or standard.\n' "$profile" >&2
      return 1
      ;;
  esac
}

# images_inventory PROFILE: the inventory of the profile, one reference per
# line (research RS-24). IMAGES_INVENTORY_FILE replaces the computation: the
# static control S39 plays the checks on inventories that it writes.
images_inventory() {
  if [ -n "${IMAGES_INVENTORY_FILE:-}" ]; then
    cat -- "$IMAGES_INVENTORY_FILE"
    return
  fi
  bash "$IMAGES_ROOT/local/scripts/image-inventory.sh" "$1"
}

# images_arch: the architecture of the engine, amd64 or arm64.
images_arch() {
  if [ -n "${IMAGES_ARCH:-}" ]; then
    printf '%s\n' "$IMAGES_ARCH"
    return
  fi
  docker version --format '{{.Server.Arch}}'
}

# images_tag_length: the number of characters of an image ID that app.sh puts
# in the tag of a built image, read where it is written.
images_tag_length() {
  awk -F'=' '$1 == "readonly TAG_LENGTH" { print $2; exit }' "$IMAGES_ROOT/local/scripts/app.sh"
}

# images_pod_records: one line per container of every pod of the cluster,
# init containers included, "<namespace>/<pod>|<container>|<phase>|<image of
# the spec>|<imageID of the status>". The spec and the status are two lists of
# the pod, joined by the name of the container: the field image of the status
# is not the one of the spec (it is an image ID when the spec names a digest),
# and the imageID is the one that tells what runs (research RS-24).
images_pod_records() {
  images_kube get pods --all-namespaces --output \
    'jsonpath={range .items[*]}{"P|"}{.metadata.namespace}{"/"}{.metadata.name}{"|"}{.status.phase}{"\n"}{range .spec.initContainers[*]}{"S|"}{.name}{"|"}{.image}{"\n"}{end}{range .spec.containers[*]}{"S|"}{.name}{"|"}{.image}{"\n"}{end}{range .status.initContainerStatuses[*]}{"R|"}{.name}{"|"}{.imageID}{"\n"}{end}{range .status.containerStatuses[*]}{"R|"}{.name}{"|"}{.imageID}{"\n"}{end}{end}' |
    awk -F'|' '
      $1 == "P" { flush(); pod = $2; phase = $3; delete image; delete id; n = 0; next }
      $1 == "S" { if (!($2 in image)) order[++n] = $2; image[$2] = $3; next }
      $1 == "R" { id[$2] = $3; next }
      function flush(   i, name) {
        for (i = 1; i <= n; i++) {
          name = order[i]
          print pod "|" name "|" phase "|" image[name] "|" id[name]
        }
      }
      END { flush() }
    '
}

# images_running_built_refs: the references under the built host that the
# containers of the cluster run, one per line, without repeats. Read by
# `task test:images` for the SBOM and the scan of the images that run.
images_running_built_refs() {
  local records
  records="$(images_pod_records)" || return 1
  printf '%s\n' "$records" | awk -F'|' -v host="$IMAGES_BUILT_HOST/" 'index($4, host) == 1 { print $4 }' | LC_ALL=C sort -u
}
