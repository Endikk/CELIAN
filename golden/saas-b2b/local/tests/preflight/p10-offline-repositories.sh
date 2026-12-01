#!/usr/bin/env bash
# control: P10
# carries: FR-016; ADR-011, conditions 1 and 10; tasks.md, gap E12-26
#
# The tests without a public registry name the repositories that the mirror
# holds in the form of its catalog (local/tests/offline/lib/offline.sh). The
# mirror serves docker.io at its root and every other registry under its own
# name (local/mirror/registries): library/postgres, but
# ghcr.io/fluxcd/source-controller and quay.io/keycloak/keycloak. Without that
# prefix, E20 and E10 cannot match what Flux and Keycloak bring in the
# standard profile.
# - image_repositories gives that form for the images of a cluster of the
#   standard profile, whatever the tag or the digest;
# - mirror_logged_gets counts the GET requests of a repository of a prefixed
#   registry answered 200, and no other: not a 404, not a HEAD, not a
#   repository of another registry that ends the same way.
# The tools that lib/e2e.sh asks for are replaced by simulated ones: nothing
# runs on the engine or on a cluster.
set -uo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)"
failures=0
cases=0
fail() {
  failures=$((failures + 1))
  printf 'FAIL: %s\n' "$1"
}

work="$(mktemp -d)" || exit 2
trap 'rm -rf "${work:?}"' EXIT
mkdir "$work/bin"
for tool in task kind kubectl; do
  printf '#!/bin/sh\nexit 0\n' >"$work/bin/$tool"
  chmod 755 "$work/bin/$tool"
done

# The log of zot: one JSON line per request.
cat >"$work/zot.log" <<'LOG'
{"method":"GET","path":"/v2/ghcr.io/fluxcd/source-controller/manifests/sha256:aa","statusCode":200}
{"method":"GET","path":"/v2/ghcr.io/fluxcd/source-controller/blobs/sha256:bb","statusCode":200}
{"method":"GET","path":"/v2/ghcr.io/fluxcd/source-controller/blobs/sha256:cc","statusCode":404}
{"method":"HEAD","path":"/v2/ghcr.io/fluxcd/source-controller/manifests/sha256:aa","statusCode":200}
{"method":"GET","path":"/v2/quay.io/fluxcd/source-controller/manifests/sha256:dd","statusCode":200}
{"method":"GET","path":"/v2/library/postgres/manifests/sha256:ee","statusCode":200}
LOG
printf '#!/bin/sh\ncat "%s"\n' "$work/zot.log" >"$work/bin/docker"
chmod 755 "$work/bin/docker"

# The images of a cluster of the standard profile, one per line.
cat >"$work/images" <<'IMAGES'
docker.io/library/postgres:18.7-trixie@sha256:1111
docker.io/envoyproxy/gateway:v1.8.0@sha256:2222
ghcr.io/fluxcd/source-controller:v1.10.2@sha256:3333
ghcr.io/fluxcd/helm-controller:v1.7.2@sha256:4444
quay.io/keycloak/keycloak:26.6.0@sha256:5555
registry.k8s.io/pause:3.10
IMAGES

# run_probe BODY: BODY runs after offline.sh is sourced, with kube_e2e answering
# the images above; sets OUTPUT.
run_probe() {
  OUTPUT="$(
    export PATH="$work/bin:$PATH"
    # shellcheck disable=SC1091 # offline.sh is checked on its own
    . "$root/local/tests/offline/lib/offline.sh"
    # shellcheck disable=SC2329 # called by image_repositories, through eval
    kube_e2e() { cat "$work/images"; }
    export E2E_ROOT="$root"
    eval "$1"
  )"
}

# docker.io is the root of the mirror: no prefix. The other registries keep theirs.
cases=$((cases + 1))
run_probe image_repositories
expected='envoyproxy/gateway
ghcr.io/fluxcd/helm-controller
ghcr.io/fluxcd/source-controller
library/postgres
quay.io/keycloak/keycloak'
[ "$OUTPUT" = "$expected" ] || fail "image_repositories is not in the form of the catalog of zot. Got: $(printf '%s' "$OUTPUT" | tr '\n' ' ')"

cases=$((cases + 1))
run_probe 'mirror_logged_gets ghcr.io/fluxcd/source-controller'
[ "$OUTPUT" = 2 ] || fail "mirror_logged_gets ghcr.io/fluxcd/source-controller counts '$OUTPUT', want 2 (two GET answered 200; not the 404, not the HEAD, not the quay.io repository)"

cases=$((cases + 1))
run_probe 'mirror_logged_gets quay.io/fluxcd/source-controller'
[ "$OUTPUT" = 1 ] || fail "mirror_logged_gets quay.io/fluxcd/source-controller counts '$OUTPUT', want 1"

cases=$((cases + 1))
run_probe 'mirror_logged_gets fluxcd/source-controller'
[ "$OUTPUT" = 0 ] || fail "mirror_logged_gets fluxcd/source-controller counts '$OUTPUT', want 0: a repository without its registry prefix is not the one under /v2/ghcr.io"

if [ "$failures" -gt 0 ]; then
  printf '%s failure(s) in %s case(s).\n' "$failures" "$cases"
  exit 1
fi
printf 'passed, %s cases.\n' "$cases"
