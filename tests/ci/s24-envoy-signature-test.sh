#!/usr/bin/env bash
# Tests of S24, golden/saas-b2b/local/tests/static/s24-envoy-signature.sh
# (spec 001, T158; ADR-005, condition 3), run with a stand-in cosign
# (tests/ci/fakes/cosign) and a copy of the files S24 reads, so they need
# neither cosign nor the network. The accepted case pins the command that
# [SECU] ran on the real image on 2026-12-01: the identity is the release
# workflow of the tag, the issuer the one of GitHub Actions. The failing
# cases are what makes S24 a control: a signature that does not verify, a
# verifier that accepts a wrong identity, no cosign, an image that is not
# the controller by digest.
#
# Usage: bash tests/ci/s24-envoy-signature-test.sh
set -euo pipefail

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
s24="$here/../../golden/saas-b2b/local/tests/static/s24-envoy-signature.sh"
need_tool="$here/../../golden/saas-b2b/tests/tools/need-tool.sh"

workdir="$(mktemp -d)"
trap 'rm -rf "$workdir"' EXIT

sum="sha256:c2243d43518bed91d3ed8c2db849a4b7a14ac9b96eb019f2ab104bb1ca8572b1"
image="docker.io/envoyproxy/gateway:v1.10.0@$sum"
identity="https://github.com/envoyproxy/gateway/.github/workflows/release.yaml@refs/tags/v1.10.0"
issuer="https://token.actions.githubusercontent.com"

failures=0

# new_golden DIR [IMAGE]: a golden repo that holds S24 and local.yml.
new_golden() {
  local dir="$1" ref="${2:-$image}"
  mkdir -p "$dir/local/tests/static" "$dir/local/tasks" "$dir/tests/tools"
  cp "$s24" "$dir/local/tests/static/s24-envoy-signature.sh"
  cp "$need_tool" "$dir/tests/tools/need-tool.sh"
  printf 'vars:\n  ENVOY_GATEWAY_IMAGE: %s\n' "$ref" >"$dir/local/tasks/local.yml"
}

# run_s24 GOLDEN MODE [PATH]: output in $workdir/out, status in $status.
run_s24() {
  status=0
  PATH="${3:-$here/fakes:$PATH}" FAKE_COSIGN_MODE="$2" FAKE_COSIGN_IMAGE="$image" \
    FAKE_COSIGN_IDENTITY="$identity" FAKE_COSIGN_ISSUER="$issuer" \
    bash "$1/local/tests/static/s24-envoy-signature.sh" >"$workdir/out" 2>&1 || status=$?
}

expect_pass() {
  if [ "$status" -ne 0 ]; then
    failures=$((failures + 1))
    printf 'FAIL %s: exit %d, wanted 0\n' "$1" "$status"
    sed 's/^/  /' "$workdir/out"
  else
    printf 'ok   %s\n' "$1"
  fi
}

# expect_fail NAME TEXT...: exit non-zero, and every TEXT in the output.
expect_fail() {
  local name="$1" text
  shift
  if [ "$status" -eq 0 ]; then
    failures=$((failures + 1))
    printf 'FAIL %s: accepted, wanted a refusal\n' "$name"
    return 0
  fi
  for text in "$@"; do
    if ! grep -F -q -e "$text" "$workdir/out"; then
      failures=$((failures + 1))
      printf 'FAIL %s: refused, but no message holds: %s\n' "$name" "$text"
      sed 's/^/  /' "$workdir/out"
      return 0
    fi
  done
  printf 'ok   %s\n' "$name"
}

new_golden "$workdir/good"
run_s24 "$workdir/good" strict
expect_pass "the controller image verifies with the identity of its release workflow"

run_s24 "$workdir/good" reject
expect_fail "a signature that does not verify fails, naming the image and the cause" \
  "$image" "no signatures found"

run_s24 "$workdir/good" any
expect_fail "a verifier that accepts a wrong identity fails the control" "wrong identity"

run_s24 "$workdir/good" strict "/usr/bin:/bin"
expect_fail "a missing cosign is refused" "wrong tool: cosign"

new_golden "$workdir/no-digest" "docker.io/envoyproxy/gateway:v1.10.0"
run_s24 "$workdir/no-digest" strict
expect_fail "a controller image without a digest is refused" "ENVOY_GATEWAY_IMAGE"

new_golden "$workdir/other-image" "docker.io/envoyproxy/ratelimit:v1.10.0@$sum"
run_s24 "$workdir/other-image" strict
expect_fail "an image that is not the controller is refused" "ENVOY_GATEWAY_IMAGE"

new_golden "$workdir/other-registry" "evil.invalid/envoyproxy/gateway:v1.10.0@$sum"
run_s24 "$workdir/other-registry" strict
expect_fail "a controller from another registry is refused" "ENVOY_GATEWAY_IMAGE"

if [ "$failures" -gt 0 ]; then
  printf '%d failure(s).\n' "$failures" >&2
  exit 1
fi
echo "S24 behaves as expected on its accepted and refused cases."
