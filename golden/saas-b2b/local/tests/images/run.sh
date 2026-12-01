#!/usr/bin/env bash
# `task test:images` (spec 001, T122; contracts/task-cli.md): the image checks
# of the environment that task up started, in the profile of the run.
# 1. E25: the image that each container of the cluster and of the engine
#    resolved is in the inventory of the profile;
# 2. E27 on the images that run: the scan of the whole inventory, which reads
#    the API and the front from the engine under the tag that the pods run,
#    without building anything (tests/scan/scan-images.sh --running-images),
#    and writes the CycloneDX SBOM of each of them and of the lock file of
#    the front into the SBOM directory;
# 3. E26: each built image has its SBOM there, non-empty.
# The three run whatever the one before says, so that one run names everything
# that fails. Needs the network (the vulnerability database, the pulled images
# of the inventory), docker, kubectl, Trivy and conftest.
#
# The SBOM directory is IMAGES_SBOM_DIR, a new directory of the run when it is
# unset; the CI keeps it as an artifact of the run (FR-020). The platform of the
# scan is the one of the engine, whose images are the ones that run.
set -uo pipefail

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091 # lib/images.sh is checked on its own
. "$here/lib/images.sh"
CDPATH='' cd -- "$IMAGES_ROOT" || exit 2

profile="$(images_profile)" || exit 2
arch="$(images_arch)" || {
  echo "task test:images: docker does not say which architecture the engine runs: is it started?" >&2
  exit 2
}
case "$arch" in
  amd64 | arm64) ;;
  *)
    printf 'task test:images: the engine runs "%s": the scan covers amd64 and arm64.\n' "$arch" >&2
    exit 2
    ;;
esac

sbom_dir="${IMAGES_SBOM_DIR:-}"
if [ -z "$sbom_dir" ]; then
  sbom_dir="$(mktemp -d)" || exit 2
fi
mkdir -p "$sbom_dir" || exit 2
work="$(mktemp -d)" || exit 2
trap 'rm -rf "${work:?}"' EXIT

printf 'task test:images: profile %s, linux/%s, SBOM in %s\n' "$profile" "$arch" "$sbom_dir"
failed=""

printf '== E25, the images that run\n'
bash "$here/e25-running-images.sh" || failed="$failed E25"

printf '== E27, the scan of the inventory, on the images that run\n'
if images_running_built_refs >"$work/running"; then
  SCAN_PROFILE="$profile" bash tests/scan/e27-pulled-images.sh \
    --platform "linux/$arch" --sbom-dir "$sbom_dir" --running-images "$work/running" || failed="$failed E27"
else
  echo "FAIL: kubectl could not list the pods of the cluster: no image to scan."
  failed="$failed E27"
fi

printf '== E26, the SBOM of each built image\n'
bash "$here/e26-sbom.sh" --sbom-dir "$sbom_dir" --arch "$arch" || failed="$failed E26"

if [ -n "$failed" ]; then
  printf 'task test:images failed:%s\n' "$failed"
  exit 1
fi
printf 'task test:images: E25, E27 and E26 passed.\n'
