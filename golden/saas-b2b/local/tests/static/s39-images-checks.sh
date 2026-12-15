#!/usr/bin/env bash
# control: S39
# carries: FR-020, FR-021; research RS-24; spec 001, T120 to T122
#
# E25 and E26 (local/tests/images/), played without a cluster and without an
# engine, on a stand-in kubectl and a stand-in docker that answer from files.
# E25 and E26 need `task up`; this control proves what they decide:
# - the real inventory of each profile (local/scripts/image-inventory.sh), a
#   cluster that runs exactly its images in the shapes that a kind cluster
#   writes (research RS-24, survey of 2026-12-01: the images of the node image
#   by name, the pulled ones by digest, the built ones loaded by kind), and
#   the containers of the project on the engine: E25 passes. That is where the
#   images that the node image preloads must be in local/security/unlisted-images;
# - then each failure that it must name: an image that the inventory does not
#   hold (node image, init container, digest, tag), an engine container
#   outside the inventory, a built image whose tag is not its ID, a built image
#   that the inventory does not build, an empty list, a container without a
#   resolved image; a pod that is not running is not read;
# - E26: an SBOM per built image passes; a missing, empty, malformed or
#   component-less one fails naming the image;
# - the wiring: task test:images reaches local/tests/images/run.sh, which runs
#   E25, the scan on the images that run (--running-images) and E26, and
#   local/tests/e2e/run.sh runs task test:images at the end of its part a.
# kubectl renders the inventory with its Kustomize, which reads no kubeconfig
# (research RS-24).
set -euo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)"
CDPATH='' cd -- "$root"
# shellcheck disable=SC1091 # sourced file, checked on its own
. tests/tools/need-tool.sh || exit 1

images_dir="local/tests/images"
e25="$images_dir/e25-running-images.sh"
e26="$images_dir/e26-sbom.sh"
# The fixture names the node of the cluster @@CLUSTER@@: the project name is put in
# when a scenario is built, so that the file holds no variable and can keep its
# digests (RS-02).
fixture_pods="$images_dir/fixtures/node-pods.txt"
problems=0

report() {
  problems=$((problems + 1))
  printf '%s\n' "$1"
}

for file in "$e25" "$e26" "$images_dir/lib/images.sh" "$fixture_pods" local/scripts/image-inventory.sh; do
  if [ ! -f "$file" ]; then
    echo "$file is missing: E25 and E26 and task test:images are written there (spec 001, T120, T122)." >&2
    exit 1
  fi
done
need_tool kubectl "S39 renders the inventory with kubectl kustomize."
real_kubectl="$(command -v kubectl)"

work="$(mktemp -d)"
trap 'rm -rf "${work:?}"' EXIT
mkdir -p "$work/bin" "$work/home/.kube"

# The stand-in kubectl: kustomize goes to the real one (the inventory renders
# files), "get pods" prints the pod records of $FAKE_PODS, anything else is a
# call that the checks must not make.
cat >"$work/bin/kubectl" <<'EOF'
#!/usr/bin/env bash
if [ "${1:-}" = kustomize ]; then
  exec "$REAL_KUBECTL" "$@"
fi
case " $* " in
  *" get pods "*) cat -- "$FAKE_PODS" ;;
  *)
    echo "fake kubectl: unexpected call: kubectl $*" >&2
    exit 99
    ;;
esac
EOF
# The stand-in docker: the four reads of E25, E26 and the runner, from files
# of $FAKE_ENGINE: the nodes and mirrors listed by label, a container by id
# ("<name> <image as configured> <image id>"), an image ID by reference, the
# repo digests by image ID. Any other call is refused.
cat >"$work/bin/docker" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
key() { printf '%s' "$1" | tr '/:@' '___'; }
case "${1:-} ${2:-}" in
  "version --format") printf '%s\n' "${FAKE_ARCH:-amd64}" ;;
  "container ls")
    case "$*" in
      *"label=io.x-k8s.kind.cluster="*) cat -- "$FAKE_ENGINE/nodes" ;;
      *"label=invalid.saas-b2b.role=registry-mirror"*) cat -- "$FAKE_ENGINE/mirrors" ;;
    esac
    ;;
  "container inspect")
    [ "$3" = --format ] && [ "$4" = '{{.Name}} {{.Config.Image}} {{.Image}}' ] || { echo "fake docker: unexpected: $*" >&2; exit 99; }
    cat -- "$FAKE_ENGINE/container-$5"
    ;;
  "image inspect")
    [ "$3" = --format ] || { echo "fake docker: unexpected: $*" >&2; exit 99; }
    case "$4" in
      '{{.Id}}') cat -- "$FAKE_ENGINE/id-$(key "$5")" ;;
      '{{json .RepoDigests}}') cat -- "$FAKE_ENGINE/rd-$(key "$5")" ;;
      *) echo "fake docker: unexpected format: $*" >&2; exit 99 ;;
    esac
    ;;
  *)
    echo "fake docker: unexpected call: docker $*" >&2
    exit 99
    ;;
esac
EOF
chmod +x "$work/bin/kubectl" "$work/bin/docker"

hex() {
  printf '%064d' 0 | tr 0 "$1"
}
key() {
  printf '%s' "$1" | tr '/:@' '___'
}

# build_scenario PROFILE DIR: the inventory of the profile in DIR/inventory, the
# pods that run exactly that in DIR/pods, and the engine in DIR/engine.
build_scenario() {
  local profile="$1" dir="$2" ref repo digest i=0 name tag id node="" mirror=""
  mkdir -p "$dir/engine"
  bash local/scripts/image-inventory.sh "$profile" >"$dir/inventory"
  sed -e 's/@@CLUSTER@@/saas-b2b/g' "$fixture_pods" >"$dir/pods"
  while IFS= read -r ref; do
    [ -n "$ref" ] || continue
    case "$ref" in
      docker.io/kindest/node:*) node="$ref" ;;
      ghcr.io/project-zot/zot:*) mirror="$ref" ;;
      saas-b2b.invalid/*)
        name="${ref#saas-b2b.invalid/}"
        name="${name%%[:@]*}"
        tag="$(printf '%s' "$name" | sha256_tag)"
        id="sha256:$tag$(hex b | cut -c1-52)"
        printf 'P|saas-b2b/%s-0|Running\nS|%s|saas-b2b.invalid/%s:%s\nR|%s|docker.io/library/import-2026-12-01@sha256:%s\n' \
          "$name" "$name" "$name" "$tag" "$name" "$(hex c)" >>"$dir/pods"
        printf '%s\n' "$id" >"$dir/engine/id-$(key "saas-b2b.invalid/$name:$tag")"
        ;;
    esac
  done <"$dir/inventory"
  # The pulled images: every inventory entry that no engine container, no
  # built image and no image of the node image accounts for.
  while IFS= read -r ref; do
    [ -n "$ref" ] || continue
    case "$ref" in
      docker.io/kindest/node:* | ghcr.io/project-zot/zot:* | saas-b2b.invalid/*) continue ;;
    esac
    grep -F -x -q -e "$ref" <(sed -e '/^[[:space:]]*#/d' -e '/^[[:space:]]*$/d' -e 's/^[[:space:]]*//' local/security/unlisted-images) && continue
    i=$((i + 1))
    repo="${ref%%[:@]*}"
    digest="${ref##*@}"
    printf 'P|pulled/pod-%s|Running\nS|c|%s\nR|c|%s@%s\n' "$i" "$ref" "$repo" "$digest" >>"$dir/pods"
  done <"$dir/inventory"
  [ -n "$node" ] && [ -n "$mirror" ] || return 1
  printf 'node1\n' >"$dir/engine/nodes"
  printf 'mirror1\n' >"$dir/engine/mirrors"
  printf '/saas-b2b-control-plane %s sha256:%s\n' "${node#docker.io/}" "$(hex d)" >"$dir/engine/container-node1"
  printf '["kindest/node@%s"]\n' "${node##*@}" >"$dir/engine/rd-$(key "sha256:$(hex d)")"
  printf '/saas-b2b-mirror %s sha256:%s\n' "$mirror" "$(hex e)" >"$dir/engine/container-mirror1"
  printf '["ghcr.io/project-zot/zot@%s"]\n' "${mirror##*@}" >"$dir/engine/rd-$(key "sha256:$(hex e)")"
}

# The first characters of the SHA-256 of the input, as many as app.sh keeps.
sha256_tag() {
  local sum
  if command -v sha256sum >/dev/null 2>&1; then
    sum="$(sha256sum | awk '{ print $1 }')"
  else
    sum="$(shasum -a 256 | awk '{ print $1 }')"
  fi
  printf '%s' "${sum:0:12}"
}

# run_e25 PROFILE DIR: E25 on the scenario of DIR, its output in $out, status in $status.
run_e25() {
  status=0
  out="$(
    REAL_KUBECTL="$real_kubectl" FAKE_PODS="$2/pods" FAKE_ENGINE="$2/engine" \
      IMAGES_INVENTORY_FILE="$2/inventory" PROFILE="$1" HOME="$work/home" PATH="$work/bin:$PATH" \
      bash "$e25" 2>&1
  )" || status=$?
}

# expect_pass NAME: the last run passed. expect_fail NAME TEXT: it failed and
# says TEXT.
expect_pass() {
  if [ "$status" -ne 0 ]; then
    report "$1: refused, it must pass:"
    printf '%s\n' "$out" | sed 's/^/    /'
  fi
}
expect_fail() {
  if [ "$status" -eq 0 ]; then
    report "$1: accepted, yet it must fail naming: $2"
  elif ! printf '%s\n' "$out" | grep -F -q -e "$2"; then
    report "$1: refused, but the output does not name: $2"
    printf '%s\n' "$out" | sed 's/^/    /'
  fi
}

# The scenario of each profile passes: the real inventory, and the images of
# the node image that kind writes in its pods. The list names the profiles of
# the project, one in a project of the lite profile.
profiles="lite standard"
for profile in $profiles; do
  base="$work/$profile"
  if ! build_scenario "$profile" "$base"; then
    report "the inventory of the $profile profile holds no node image or no mirror image: local/scripts/image-inventory.sh $profile"
    continue
  fi
  run_e25 "$profile" "$base"
  expect_pass "E25, $profile, every running image in the inventory"
done

# The failure cases play on the lite scenario.
base="$work/lite"
if [ -d "$base/engine" ]; then
  case_dir="$work/case"
  new_case() {
    rm -rf "$case_dir"
    cp -R "$base" "$case_dir"
  }

  new_case
  awk '$0 !~ /^registry\.k8s\.io\/etcd:/' "$base/inventory" >"$case_dir/inventory"
  run_e25 lite "$case_dir"
  expect_fail "E25, an image of the node image that the inventory does not hold" "registry.k8s.io/etcd:3.6.8-0"

  new_case
  printf 'P|pulled/extra|Running\nS|init-extra|ghcr.io/example/extra:1@sha256:%s\nS|main|ghcr.io/example/main:1@sha256:%s\nR|init-extra|ghcr.io/example/extra@sha256:%s\nR|main|ghcr.io/example/main@sha256:%s\n' \
    "$(hex 1)" "$(hex 2)" "$(hex 1)" "$(hex 2)" >>"$case_dir/pods"
  run_e25 lite "$case_dir"
  expect_fail "E25, an init container whose digest the inventory does not hold" "container init-extra: runs ghcr.io/example/extra@sha256:$(hex 1)"
  expect_fail "E25, a container whose digest the inventory does not hold" "container main: runs ghcr.io/example/main@sha256:$(hex 2)"

  new_case
  printf '/saas-b2b-mirror ghcr.io/project-zot/zot:v0@sha256:%s sha256:%s\n' "$(hex 9)" "$(hex e)" >"$case_dir/engine/container-mirror1"
  run_e25 lite "$case_dir"
  expect_fail "E25, an engine container whose digest the inventory does not hold" "ghcr.io/project-zot/zot:v0@sha256:$(hex 9)"

  new_case
  printf '["ghcr.io/project-zot/zot@sha256:%s"]\n' "$(hex 8)" >"$case_dir/engine/rd-$(key "sha256:$(hex e)")"
  run_e25 lite "$case_dir"
  expect_fail "E25, an engine container whose image is not the one it was asked for" "is not the one of"

  new_case
  api_tag="$(grep -F 'saas-b2b.invalid/api:' "$case_dir/pods" | head -n 1 | sed 's/.*api://')"
  printf 'sha256:%s\n' "$(hex a)" >"$case_dir/engine/id-$(key "saas-b2b.invalid/api:$api_tag")"
  run_e25 lite "$case_dir"
  expect_fail "E25, a built image whose tag is not its ID" "the tag of saas-b2b.invalid/api:$api_tag is not the first 12 characters"

  new_case
  printf 'P|saas-b2b/ghost-0|Running\nS|ghost|saas-b2b.invalid/ghost:aaaaaaaaaaaa\nR|ghost|docker.io/library/import-2026-12-01@sha256:%s\n' "$(hex c)" >>"$case_dir/pods"
  run_e25 lite "$case_dir"
  expect_fail "E25, a built image that the inventory does not build" "saas-b2b.invalid/ghost is not an image that the inventory"

  new_case
  printf 'P|saas-b2b/api-1|Running\nS|api|saas-b2b.invalid/api:cccccccccccc\nR|api|docker.io/library/import-2026-12-01@sha256:%s\n' "$(hex c)" >>"$case_dir/pods"
  run_e25 lite "$case_dir"
  expect_fail "E25, a built image that the engine does not hold" "the engine holds no image saas-b2b.invalid/api:cccccccccccc"

  new_case
  printf 'P|kube-system/extra|Running\nS|c|registry.k8s.io/kube-apiserver:v9.9.9\nR|c|sha256:%s\n' "$(hex 5)" >>"$case_dir/pods"
  run_e25 lite "$case_dir"
  expect_fail "E25, an image held by name whose tag the inventory does not list" "registry.k8s.io/kube-apiserver:v9.9.9"

  new_case
  : >"$case_dir/pods"
  run_e25 lite "$case_dir"
  expect_fail "E25, no container in the cluster" "no container in the cluster"

  new_case
  printf 'P|pulled/unresolved|Running\nS|waiting|ghcr.io/example/waiting:1\nR|waiting|\n' >>"$case_dir/pods"
  run_e25 lite "$case_dir"
  expect_fail "E25, a running container without a resolved image" "container waiting: runs ghcr.io/example/waiting:1, which has no resolved image"

  new_case
  printf 'P|pulled/pending|Pending\nS|waiting|ghcr.io/example/waiting:1\n' >>"$case_dir/pods"
  run_e25 lite "$case_dir"
  expect_pass "E25, a pod that is pending is not read"

  new_case
  : >"$case_dir/engine/nodes"
  : >"$case_dir/engine/mirrors"
  run_e25 lite "$case_dir"
  expect_fail "E25, no container of the project on the engine" "no container of the project on the engine"
fi

# E26 on the built images of the lite inventory.
sbom_dir="$work/sbom"
write_sbom() {
  printf '{\n  "bomFormat": "CycloneDX",\n  "specVersion": "1.7",\n  "components": [\n    {"type": "library", "name": "example"}\n  ]\n}\n' >"$1"
}
run_e26() {
  status=0
  out="$(
    IMAGES_INVENTORY_FILE="$work/lite/inventory" PROFILE=lite HOME="$work/home" PATH="$work/bin:$PATH" \
      bash "$e26" --sbom-dir "$sbom_dir" --arch amd64 2>&1
  )" || status=$?
}
if [ -f "$work/lite/inventory" ]; then
  rm -rf "$sbom_dir"
  mkdir -p "$sbom_dir"
  write_sbom "$sbom_dir/api-amd64.cdx.json"
  write_sbom "$sbom_dir/front-amd64.cdx.json"
  run_e26
  if [ "$status" -ne 0 ]; then
    report "E26, an SBOM for each built image: refused, it must pass:"
    printf '%s\n' "$out" | sed 's/^/    /'
  fi

  rm -f "$sbom_dir/api-amd64.cdx.json"
  run_e26
  expect_fail "E26, an image without SBOM" "saas-b2b.invalid/api has no SBOM"

  : >"$sbom_dir/api-amd64.cdx.json"
  run_e26
  expect_fail "E26, an empty SBOM" "saas-b2b.invalid/api has an empty SBOM"

  printf '{"bomFormat": "SPDX"}\n' >"$sbom_dir/api-amd64.cdx.json"
  run_e26
  expect_fail "E26, an SBOM that is not CycloneDX" "saas-b2b.invalid/api has an SBOM that is not CycloneDX JSON"

  write_sbom "$sbom_dir/api-amd64.cdx.json"
  printf '{\n  "bomFormat": "CycloneDX",\n  "components": [],\n  "x": 1\n}\n' >"$sbom_dir/front-amd64.cdx.json"
  run_e26
  expect_fail "E26, an SBOM without components" "saas-b2b.invalid/front has an SBOM without components"
fi

# The wiring: the public task, its helper, the runner, the end of part a.
taskfile_task() {
  awk -v want="  $1:" '$0 == want { inside = 1; next } inside && /^  [A-Za-z0-9:_-]+:/ { exit } inside { print }' "$2"
}
if ! taskfile_task 'test:images' Taskfile.yml | grep -q -F -e '- task: local:test-images'; then
  report "Taskfile.yml: no public task test:images that runs local:test-images (contracts/task-cli.md)."
fi
if ! taskfile_task 'test-images' local/tasks/local.yml | grep -q -F -e 'bash local/tests/images/run.sh'; then
  report "local/tasks/local.yml: no task test-images that runs local/tests/images/run.sh."
fi
if [ ! -f "$images_dir/run.sh" ]; then
  report "$images_dir/run.sh is missing: task test:images runs it (spec 001, T122)."
else
  for call in 'e25-running-images.sh' 'e26-sbom.sh' 'tests/scan/e27-pulled-images.sh' '--running-images'; do
    if ! grep -q -F -e "$call" "$images_dir/run.sh"; then
      report "$images_dir/run.sh does not call $call: task test:images reads the images that run, scans them and checks their SBOM (T122)."
    fi
  done
fi
if ! grep -q -F -e '--running-images' tests/scan/scan-images.sh; then
  report "tests/scan/scan-images.sh has no --running-images: the scan of task test:images reads the built images that run, it does not build its own (research RS-24)."
fi
e2e_code="$(grep -v -E '^[[:space:]]*#' local/tests/e2e/run.sh)"
if ! grep -q -F -e 'task up' <<<"$e2e_code" || ! grep -q -F -e 'task test:images' <<<"$e2e_code"; then
  report "local/tests/e2e/run.sh does not run task up then task test:images after the tests of its part a (T123, T146)."
fi

[ "$problems" -eq 0 ] || exit 1
echo "E25 and E26 decide as expected on both profiles, and task test:images is wired."
