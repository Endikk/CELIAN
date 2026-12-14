#!/usr/bin/env bash
# control: S24
# network: yes
# carries: FR-008; ADR-005, condition 3
#
# The controller image of Envoy Gateway, the one of local/tasks/local.yml by
# tag and digest, carries a cosign signature of the release workflow of
# envoyproxy/gateway. The workflow (.github/workflows/release.yaml at the tag)
# runs `cosign sign --yes` on the digest of the multi-arch index, with the
# OIDC identity of GitHub Actions and no key. The signature is kept in the
# registry and in the Rekor log. The verification is the one of the project
# (site/content/en/v1.10/install/verify-images.md at the tag v1.10.0), run
# with the image by digest so that the digest that task up loads is the one
# that was signed:
#   cosign verify <image> \
#     --certificate-identity https://github.com/envoyproxy/gateway/.github/workflows/release.yaml@refs/tags/<tag> \
#     --certificate-oidc-issuer https://token.actions.githubusercontent.com
# The identity follows the tag of the image: a Renovate PR that moves the
# controller to a release that is not signed by that workflow fails here. The
# control then proves itself: the same image with an identity that is not the
# workflow must fail, else cosign checks nothing. The proxy is not covered:
# its signature is not established (ADR-005, condition 3).
#
# Needs cosign on PATH (tests/tools/install.sh <dir> cosign) and the network
# (docker.io, the Sigstore TUF root and Rekor). run-static.sh skips a control
# that carries "# network: yes", so that task check works offline; the job
# envoy-render of golden-saas-b2b.yml runs this script directly, after its
# cases (tests/ci/s24-envoy-signature-test.sh).
set -uo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)"
CDPATH='' cd -- "$root" || exit 2
# shellcheck disable=SC1091 # sourced file, checked on its own
. tests/tools/need-tool.sh || exit 1

tasks_file="local/tasks/local.yml"
readonly ISSUER="https://token.actions.githubusercontent.com"
readonly WORKFLOW="https://github.com/envoyproxy/gateway/.github/workflows/release.yaml"

need_tool cosign "run tests/tools/install.sh <dir> cosign, then put <dir> on PATH."

image="$(awk '$1 == "ENVOY_GATEWAY_IMAGE:" { print $2; exit }' "$tasks_file" 2>/dev/null)"
if ! [[ $image =~ ^docker\.io/envoyproxy/gateway:(v[0-9]+\.[0-9]+\.[0-9]+)@sha256:[0-9a-f]{64}$ ]]; then
  echo "$tasks_file: ENVOY_GATEWAY_IMAGE \"$image\" is not docker.io/envoyproxy/gateway:vX.Y.Z@sha256:<digest>." >&2
  exit 1
fi
tag="${BASH_REMATCH[1]}"

work="$(mktemp -d)" || exit 2
trap 'rm -rf "${work:?}"' EXIT
# cosign keeps its TUF cache under HOME: a temporary one leaves nothing behind.
export HOME="$work"

identity="$WORKFLOW@refs/tags/$tag"
if ! out="$(cosign verify "$image" --certificate-identity "$identity" \
  --certificate-oidc-issuer "$ISSUER" 2>&1)"; then
  echo "The signature of $image does not verify with identity $identity and issuer $ISSUER (ADR-005, condition 3):" >&2
  printf '%s\n' "$out" | tail -n 5 >&2
  exit 1
fi

wrong="$WORKFLOW-not-the-release@refs/tags/$tag"
if cosign verify "$image" --certificate-identity "$wrong" \
  --certificate-oidc-issuer "$ISSUER" >/dev/null 2>&1; then
  echo "cosign verified $image with a wrong identity, $wrong: the verification checks nothing (wrong identity accepted)." >&2
  exit 1
fi
echo "$image is signed by the release workflow of envoyproxy/gateway at $tag."
