#!/usr/bin/env bash
# control: E26
# carries: FR-020; spec 001, story 7, scenario 9; research RS-22
#
# The SBOM of each image that the project builds (spec 001, T120): for every
# image under saas-b2b.invalid in the inventory of the profile, a file
# <name>-<arch>.cdx.json in the directory given, non-empty, CycloneDX JSON,
# with components. The scan writes them (tests/scan/scan-images.sh) under that
# name; the CI keeps the directory as an artifact of the run. A missing, empty
# or malformed SBOM fails the check, naming the image (FR-020).
#
# Usage: e26-sbom.sh --sbom-dir <directory> [--arch amd64|arm64]
# The architecture is the one of the engine when it is not given. PROFILE gives
# the profile, else the one task up retains.
set -uo pipefail
# shellcheck disable=SC1091 # lib/images.sh is checked on its own
. "$(dirname -- "${BASH_SOURCE[0]}")/lib/images.sh"

usage="usage: e26-sbom.sh --sbom-dir <directory> [--arch amd64|arm64]"
sbom_dir=""
arch=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --sbom-dir)
      [ "$#" -ge 2 ] || {
        echo "$usage" >&2
        exit 2
      }
      sbom_dir="$2"
      shift 2
      ;;
    --arch)
      [ "$#" -ge 2 ] || {
        echo "$usage" >&2
        exit 2
      }
      arch="$2"
      shift 2
      ;;
    *)
      echo "$usage" >&2
      exit 2
      ;;
  esac
done
[ -n "$sbom_dir" ] || {
  echo "$usage" >&2
  exit 2
}
if [ -z "$arch" ]; then
  arch="$(images_arch)" || exit 2
fi
case "$arch" in
  amd64 | arm64) ;;
  *)
    printf 'E26: "%s" is not an architecture of the scan: amd64 or arm64.\n' "$arch" >&2
    exit 2
    ;;
esac

profile="$(images_profile)" || exit 2
inventory="$(images_inventory "$profile")" || {
  printf 'E26: the inventory of the %s profile fails (message above).\n' "$profile"
  exit 1
}

built=0
while IFS= read -r ref; do
  case "$ref" in
    "$IMAGES_BUILT_HOST"/*) ;;
    *) continue ;;
  esac
  name="${ref#"$IMAGES_BUILT_HOST"/}"
  name="${name%%[:@]*}"
  repository="$IMAGES_BUILT_HOST/$name"
  built=$((built + 1))
  file="$sbom_dir/$name-$arch.cdx.json"
  if [ ! -f "$file" ]; then
    images_fail "$repository has no SBOM: $file does not exist"
  elif [ ! -s "$file" ]; then
    images_fail "$repository has an empty SBOM: $file"
  elif ! grep -q -F '"bomFormat": "CycloneDX"' "$file"; then
    images_fail "$repository has an SBOM that is not CycloneDX JSON: $file"
  elif ! grep -q -F '"components"' "$file" || grep -q -E '"components":[[:space:]]*\[\]' "$file"; then
    images_fail "$repository has an SBOM without components: $file"
  else
    printf 'note: SBOM of %s for %s: %s, %s bytes.\n' "$repository" "$arch" "$file" "$(wc -c <"$file" | tr -d ' ')"
  fi
done <<<"$inventory"
[ "$built" -gt 0 ] || images_fail "the inventory of the $profile profile holds no image under $IMAGES_BUILT_HOST: the API and the front are built, and each has an SBOM (FR-020)"

images_finish
