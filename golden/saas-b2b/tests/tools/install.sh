#!/usr/bin/env bash
# Installs the tools of `task check` into a directory: Task, conftest, kubeconform,
# Kustomize, OpenTofu, Trivy and Betterleaks, from their GitHub releases. Each archive
# is checked against the SHA-256 written in SHA256SUMS, next to this script, before it
# is opened. No third-party GitHub Action is involved (spec 001, T011), and never
# the actions of Trivy (S26).
#
# Usage: tests/tools/install.sh <directory> [task|conftest|kubeconform|tofu|trivy|kustomize|betterleaks|cosign|kind|kubectl ...]
# Without a tool name, the first six are installed. A job that needs fewer
# names them, so that it downloads and runs nothing else. kind and kubectl are
# for the CI only (spec 001, tasks.md, gaps 26 and 40): they install on request,
# on Linux amd64, the runner, and never by default. Betterleaks and cosign
# install on request too, never by default (S37): only the jobs and hooks that
# scan for secrets name them, and Betterleaks takes a private copy of cosign
# when cosign is not asked for.
#
# Betterleaks (ADR-017, conditions 2, 4 and 5, and its Complément du 2026-12-01):
# the signature is checked once, when the version is pinned, not at each run.
# checksums.txt of the release and its bundle checksums.txt.sigstore.json are
# kept next to this script, betterleaks-v<version>-checksums.txt and its
# .sigstore.json, each with a line in SHA256SUMS. verify-betterleaks-signature.sh
# runs cosign verify-blob on them, which pins the signer: the release workflow of
# Betterleaks at the tag of BETTERLEAKS_VERSION, issued by GitHub Actions (the
# identity read in the certificate of the bundle of 1.10.1, with openssl, on
# 2026-12-01). A job of CELIAN runs it when these files or the version change.
# Each run here downloads the archive alone: its sum must equal the line of SHA256SUMS
# and the line of the kept checksums.txt. cosign is not installed unless asked for
# by name, which only that job does; its own sums come from cosign_checksums.txt of
# its release, whose bundle cosign verified (signer
# keyless@projectsigstore.iam.gserviceaccount.com, issuer https://accounts.google.com,
# read in its certificate on 2026-12-05 for 3.1.6). A new Betterleaks version needs its
# checksums.txt and bundle kept, verified, and the lines of its archives in SHA256SUMS.
# Then put <directory> on PATH. Linux and macOS, amd64 and arm64.
#
# kind: the version is KIND_VERSION of local/scripts/lib/preflight-checks.sh,
# the one that task up compares with the kind of the machine. kubectl: the
# constant below, on the Kubernetes minor of platform.yaml (S32). Both sums are
# in SHA256SUMS, from the files that the releases publish (kind-linux-amd64.sha256sum
# of the kind release, kubectl.sha256 of dl.k8s.io), read on 2026-11-26 for kind
# and on 2026-12-05 for kubectl.
#
# Versions and sums: research RS-09 (Task) and RS-18 (conftest), read on
# 2026-11-23, RS-22 (Trivy), read on 2026-11-25, OpenTofu 1.13.10, from
# tofu_1.13.10_SHA256SUMS of its release, read on 2026-12-05, and RS-18
# (kubeconform), read on 2026-11-26, from
# the checksum files that each release publishes. A new version changes the
# constant below and its lines in SHA256SUMS together. For Trivy, the security reviewer
# first checks the sigstore signature of the checksum file with cosign
# (research RS-22), then copies the sums.
#
# kubectl stays on the Kubernetes minor of platform.yaml: a rule of
# renovate.json (allowedVersions, checked by S23) refuses another minor.
# Renovate proposes the new versions: a custom manager of renovate.json (in
# CELIAN, the one at the root) reads the "# renovate:" comment above each
# constant, under the delay of 7 days. It changes the constant only, and no
# manager updates SHA256SUMS. Its PR fails in CI, this script finding no sum
# for the new archives, until the lines of the new version are written by
# hand in SHA256SUMS, from the checksum file of the release, in the same PR.
set -euo pipefail

# renovate: datasource=github-releases depName=go-task/task
TASK_VERSION="3.54.0"
# renovate: datasource=github-releases depName=open-policy-agent/conftest
CONFTEST_VERSION="0.71.1"
# renovate: datasource=github-releases depName=yannh/kubeconform
KUBECONFORM_VERSION="0.8.0"
# renovate: datasource=github-releases depName=opentofu/opentofu
TOFU_VERSION="1.13.10"
# renovate: datasource=github-releases depName=aquasecurity/trivy
TRIVY_VERSION="0.76.2"
# renovate: datasource=github-releases depName=kubernetes/kubernetes
KUBECTL_VERSION="1.36.7"
# Branch v1 of Betterleaks, 1.10.0 at least (GHSA-93cv-92xc-php5; ADR-017,
# conditions 2 and 9). 2.0.0 changes the command line: it comes after a new benchmark.
# renovate: datasource=github-releases depName=betterleaks/betterleaks
BETTERLEAKS_VERSION="1.10.1"
# Verifies the signature of the checksums of Betterleaks. 3.1.6 was published on
# 2026-11-25, more than the 7 days of principle VI before it was pinned on
# 2026-12-05, and fixes four advisories (GHSA-2x42-5f92-cm4x, GHSA-vv3j-mww7-7h5p,
# GHSA-m887-h3mp-ww97, GHSA-8984-84r5-8mvx; release notes read on 2026-12-05).
# renovate: datasource=github-releases depName=sigstore/cosign
COSIGN_VERSION="3.1.6"
# The Kustomize that stands for the one of Config Sync 1.25.2 in S09: the
# upstream release under the build that Config Sync runs, v5.4.2-gke.11, which
# Google publishes in a bucket and not on GitHub (research RS-14, read on
# 2026-11-30). Not a _VERSION constant and under no renovate comment, on purpose:
# it moves with Config Sync, by hand, together with S09, never on its own.
KUSTOMIZE_STAND_IN="5.4.2"

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
sums_file="$here/SHA256SUMS"
preflight_checks="$here/../../local/scripts/lib/preflight-checks.sh"

die() {
  echo "install.sh: $1" >&2
  exit 1
}

[ "$#" -ge 1 ] || die "usage: tests/tools/install.sh <directory> [task|conftest|kubeconform|tofu|trivy|kustomize|betterleaks|cosign|kind|kubectl ...]"
dest="$1"
shift
tools=" $* "
if [ "$#" -eq 0 ]; then
  tools=" task conftest kubeconform tofu trivy kustomize "
fi
for name in "$@"; do
  case "$name" in
    task | conftest | kubeconform | tofu | trivy | kustomize | betterleaks | cosign | kind | kubectl) ;;
    *) die "unknown tool $name: task, conftest, kubeconform, tofu, trivy, kustomize, betterleaks, cosign, kind or kubectl." ;;
  esac
done

# True when tool $1 is among those asked for.
wanted() {
  case "$tools" in
    *" $1 "*) return 0 ;;
    *) return 1 ;;
  esac
}

case "$(uname -s)" in
  Linux) os="linux" ;;
  Darwin) os="darwin" ;;
  *) die "unsupported system $(uname -s): Linux and macOS only." ;;
esac
case "$(uname -m)" in
  x86_64 | amd64) arch="amd64" ;;
  arm64 | aarch64) arch="arm64" ;;
  *) die "unsupported processor $(uname -m): amd64 and arm64 only." ;;
esac

# Before anything is created: on another system, the call fails without
# leaving a directory behind.
if wanted kind || wanted kubectl; then
  [ "$os" = linux ] && [ "$arch" = amd64 ] ||
    die "kind and kubectl install on Linux amd64 only, the runner of the CI; found $os $arch."
fi

sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | awk '{ print $1 }'
  else
    shasum -a 256 "$1" | awk '{ print $1 }'
  fi
}

# Expected SHA-256 of release asset $1 ("<owner>/<repo>/<tag>/<file>"; the tag of
# kustomize holds a slash: kustomize/v<version>).
expected_sum() {
  awk -v key="$1" '$2 == key { print $1; found = 1 } END { if (!found) exit 1 }' "$sums_file"
}

workdir="$(mktemp -d)"
trap 'rm -rf "$workdir"' EXIT
mkdir -p "$dest"

# Downloads release asset $1, checks it, unpacks it and copies binary $2.
install_binary() {
  local key="$1" binary="$2" owner repo tag file url archive expected actual found count
  wanted "$binary" || return 0
  owner="$(printf '%s' "$key" | cut -d / -f 1)"
  repo="$(printf '%s' "$key" | cut -d / -f 2)"
  file="${key##*/}"
  tag="${key#"$owner/$repo/"}"
  tag="${tag%/"$file"}"
  url="https://github.com/$owner/$repo/releases/download/$tag/$file"
  archive="$workdir/$file"

  expected="$(expected_sum "$key")" || die "no SHA-256 for $key in $sums_file."
  curl --fail --silent --show-error --location --proto '=https' --tlsv1.2 \
    --retry 5 --retry-all-errors --retry-delay 3 --output "$archive" "$url"
  actual="$(sha256_of "$archive")"
  if [ "$actual" != "$expected" ]; then
    die "SHA-256 mismatch for $file: expected $expected, got $actual. Nothing installed."
  fi

  mkdir -p "$workdir/$binary"
  tar -xzf "$archive" -C "$workdir/$binary"
  count="$(find "$workdir/$binary" -type f -name "$binary" | wc -l | tr -d ' ')"
  [ "$count" = "1" ] || die "expected one file named $binary in $file, found $count."
  found="$(find "$workdir/$binary" -type f -name "$binary")"
  cp "$found" "$dest/$binary"
  chmod 0755 "$dest/$binary"
  echo "Installed $binary from $file, SHA-256 checked."
}

# Downloads the single binary at URL $3, checks it against the sum of key $1
# in SHA256SUMS, and installs it at path $4 under the name $2 in the messages.
fetch_plain() {
  local key="$1" binary="$2" url="$3" target="$4" file expected actual
  expected="$(expected_sum "$key")" || die "no SHA-256 for $key in $sums_file."
  file="$workdir/$binary.download"
  curl --fail --silent --show-error --location --proto '=https' --tlsv1.2 \
    --retry 5 --retry-all-errors --output "$file" "$url"
  actual="$(sha256_of "$file")"
  if [ "$actual" != "$expected" ]; then
    die "SHA-256 mismatch for $binary from $url: expected $expected, got $actual. Nothing installed."
  fi
  install -m 0755 "$file" "$target"
  echo "Installed $binary from $url, SHA-256 checked."
}

# Same, into the destination directory, when tool $2 is asked for. For kind,
# kubectl and cosign, which release a bare executable and no archive.
install_plain() {
  local key="$1" binary="$2" url="$3"
  wanted "$binary" || return 0
  fetch_plain "$key" "$binary" "$url" "$dest/$binary"
}

if wanted kind; then
  [ -f "$preflight_checks" ] || die "$preflight_checks is missing: it holds KIND_VERSION."
  kind_version="$(awk -F'"' '/^KIND_VERSION=/ { print $2; exit }' "$preflight_checks")"
  [[ $kind_version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "no KIND_VERSION in $preflight_checks."
  install_plain "kubernetes-sigs/kind/v$kind_version/kind-linux-amd64" kind \
    "https://github.com/kubernetes-sigs/kind/releases/download/v$kind_version/kind-linux-amd64"
fi
install_plain "kubernetes/kubernetes/v$KUBECTL_VERSION/kubectl-linux-amd64" kubectl \
  "https://dl.k8s.io/release/v$KUBECTL_VERSION/bin/linux/amd64/kubectl"

install_binary "go-task/task/v$TASK_VERSION/task_${os}_${arch}.tar.gz" task

case "$os" in
  linux) conftest_os="Linux" ;;
  darwin) conftest_os="Darwin" ;;
esac
case "$arch" in
  amd64) conftest_arch="x86_64" ;;
  arm64) conftest_arch="arm64" ;;
esac
install_binary \
  "open-policy-agent/conftest/v$CONFTEST_VERSION/conftest_${CONFTEST_VERSION}_${conftest_os}_${conftest_arch}.tar.gz" \
  conftest

install_binary "yannh/kubeconform/v$KUBECONFORM_VERSION/kubeconform-${os}-${arch}.tar.gz" kubeconform

install_binary "opentofu/opentofu/v$TOFU_VERSION/tofu_${TOFU_VERSION}_${os}_${arch}.tar.gz" tofu

install_binary "kubernetes-sigs/kustomize/kustomize/v$KUSTOMIZE_STAND_IN/kustomize_v${KUSTOMIZE_STAND_IN}_${os}_${arch}.tar.gz" kustomize

case "$os" in
  linux) trivy_os="Linux" ;;
  darwin) trivy_os="macOS" ;;
esac
case "$arch" in
  amd64) trivy_arch="64bit" ;;
  arm64) trivy_arch="ARM64" ;;
esac
install_binary \
  "aquasecurity/trivy/v$TRIVY_VERSION/trivy_${TRIVY_VERSION}_${trivy_os}-${trivy_arch}.tar.gz" \
  trivy

cosign_key="sigstore/cosign/v$COSIGN_VERSION/cosign-${os}-${arch}"
cosign_url="https://github.com/sigstore/cosign/releases/download/v$COSIGN_VERSION/cosign-${os}-${arch}"
install_plain "$cosign_key" cosign "$cosign_url"

# Betterleaks names its x86-64 archives x64.
case "$arch" in
  amd64) betterleaks_arch="x64" ;;
  arm64) betterleaks_arch="arm64" ;;
esac
if wanted betterleaks; then
  betterleaks_file="betterleaks_${BETTERLEAKS_VERSION}_${os}_${betterleaks_arch}.tar.gz"
  betterleaks_key="betterleaks/betterleaks/v$BETTERLEAKS_VERSION/$betterleaks_file"
  betterleaks_kept="$here/betterleaks-v$BETTERLEAKS_VERSION-checksums.txt"
  [ -f "$betterleaks_kept" ] || die "$betterleaks_kept is missing: it is the signed checksums.txt of Betterleaks $BETTERLEAKS_VERSION, kept in the repository."
  kept_expected="$(expected_sum "betterleaks/betterleaks/v$BETTERLEAKS_VERSION/checksums.txt")" ||
    die "no SHA-256 for the kept checksums.txt of Betterleaks $BETTERLEAKS_VERSION in $sums_file."
  if [ "$(sha256_of "$betterleaks_kept")" != "$kept_expected" ]; then
    die "$betterleaks_kept changed since its signature was verified: its sum is not the one of $sums_file. Nothing installed."
  fi
  signed="$(awk -v name="$betterleaks_file" '$2 == name { print $1; found = 1 } END { if (!found) exit 1 }' "$betterleaks_kept")" ||
    die "$betterleaks_file is not in $betterleaks_kept."
  pinned="$(expected_sum "$betterleaks_key")" || die "no SHA-256 for $betterleaks_key in $sums_file."
  if [ "$signed" != "$pinned" ]; then
    die "$sums_file holds $pinned for $betterleaks_file, the signed checksums.txt holds $signed. Nothing installed."
  fi
  install_binary "$betterleaks_key" betterleaks
fi

if wanted task; then "$dest/task" --version; fi
if wanted conftest; then "$dest/conftest" --version; fi
if wanted kubeconform; then "$dest/kubeconform" -v; fi
if wanted tofu; then "$dest/tofu" version; fi
if wanted trivy; then "$dest/trivy" --version; fi
if wanted kustomize; then "$dest/kustomize" version; fi
if wanted kind; then "$dest/kind" version; fi
if wanted kubectl; then "$dest/kubectl" version --client; fi
if wanted betterleaks; then "$dest/betterleaks" version; fi
