#!/usr/bin/env bash
# Verifies the signature of the checksums of Betterleaks that are kept in the
# repository: betterleaks-v<version>-checksums.txt and its bundle, next to
# this script. Run when the version is pinned or changes, and by the job
# betterleaks-signature of CELIAN when these files or the version change
# (ADR-017, condition 4 and Complément du 2026-12-01). install.sh checks the
# sum of the archive against those files at each run, and downloads no signature.
#
# cosign verify-blob pins the signer: the release workflow of Betterleaks at the
# tag of BETTERLEAKS_VERSION, issued by GitHub Actions. The identity is built
# from the version of install.sh. A new version brings its own identity, which
# is read in the certificate of its bundle, never from memory:
#   jq -r '.verificationMaterial.certificate.rawBytes' <bundle> | base64 -d |
#     openssl x509 -inform DER -noout -text
#
# Usage: tests/tools/verify-betterleaks-signature.sh
# Needs cosign on the PATH: tests/tools/install.sh <directory> cosign, then put
# <directory> on the PATH. Needs the network once: cosign fetches the trust
# root of Sigstore.
set -euo pipefail

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

die() {
  echo "verify-betterleaks-signature.sh: $1" >&2
  exit 1
}

command -v cosign >/dev/null 2>&1 ||
  die "cosign is not installed: run tests/tools/install.sh <dir> cosign, then put <dir> on the PATH."

version="$(sed -n -e 's/^BETTERLEAKS_VERSION="\([0-9][0-9.]*\)"$/\1/p' "$here/install.sh" | head -n 1)"
[ -n "$version" ] || die "no BETTERLEAKS_VERSION in $here/install.sh."

kept="$here/betterleaks-v$version-checksums.txt"
bundle="$kept.sigstore.json"
[ -f "$kept" ] || die "$kept is missing."
[ -f "$bundle" ] || die "$bundle is missing."

# The kept files are the ones that SHA256SUMS pins (S37 checks it too).
for name in checksums.txt checksums.txt.sigstore.json; do
  file="$here/betterleaks-v$version-$name"
  want="$(awk -v key="betterleaks/betterleaks/v$version/$name" '$2 == key { print $1 }' "$here/SHA256SUMS")"
  if command -v sha256sum >/dev/null 2>&1; then
    have="$(sha256sum "$file" | awk '{ print $1 }')"
  else
    have="$(shasum -a 256 "$file" | awk '{ print $1 }')"
  fi
  [ -n "$want" ] || die "no line for betterleaks/betterleaks/v$version/$name in SHA256SUMS."
  [ "$want" = "$have" ] || die "$file has the sum $have, SHA256SUMS holds $want."
done

cosign verify-blob "$kept" \
  --bundle "$bundle" \
  --certificate-identity "https://github.com/betterleaks/betterleaks/.github/workflows/release.yml@refs/tags/v$version" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com"
echo "Signature of checksums.txt of Betterleaks v$version verified."
