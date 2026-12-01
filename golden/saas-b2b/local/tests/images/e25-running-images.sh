#!/usr/bin/env bash
# control: E25
# carries: FR-021; spec 001, story 7, scenario 9; research RS-24; ADR-011, condition 8
#
# The images that run (spec 001, T120), on the environment that task up left:
# the image that each container resolved, in the cluster and on the engine, is
# in the inventory that the scan reads (local/scripts/image-inventory.sh for
# the profile). A container whose image the inventory does not hold is an image
# that no scan has seen, and the check fails naming it (FR-021).
#
# In the cluster, every container of every pod that runs or ended, init
# containers included. What identifies the image is the imageID of the pod
# status, never its image field (research RS-24, survey of 2026-12-01):
# - "<repository>@sha256:<digest>": the node pulled the image; the digest is the
#   one that the manifest pinned, and it must be in the inventory;
# - "sha256:<image ID>" or "docker.io/library/import-<date>@sha256:<digest>":
#   the node holds the image by name, because it came with the node image
#   (kube-system, local-path-storage) or because kind load put it there (the
#   API and the front). The digest says nothing then: kind writes the one of the
#   archive it imported, which no registry knows. The image is identified by
#   its name as the pod spec writes it:
#   - under saas-b2b.invalid, a built image: its repository is in the
#     inventory, and the engine holds an image of that name whose ID begins
#     with its tag, which is how app.sh derives the tag (the first characters of
#     the image ID), so the image that runs is the one of the engine;
#   - anywhere else, an image of the node image: its repository and tag are those
#     of an entry of the inventory (local/security/unlisted-images, whose
#     digests the scan reads; the node image, pinned by digest, fixes what
#     it carries).
# On the engine, the containers of the project, the nodes of the kind cluster
# and the mirror, found by their labels: the image of each is named with a digest
# that is in the inventory, and the engine knows that digest for the image
# the container runs. Any other container of the machine is not read. An empty
# list proves nothing: no pod and no container is a failure.
# A pod that is neither Running nor Succeeded is not read, and is counted.
#
# Needs the environment that task up started, kubectl and docker. PROFILE gives
# the profile, else the one task up retains. Run by `task test:images`.
set -uo pipefail
# shellcheck disable=SC1091 # lib/images.sh is checked on its own
. "$(dirname -- "${BASH_SOURCE[0]}")/lib/images.sh"

profile="$(images_profile)" || exit 2
inventory="$(images_inventory "$profile")" || {
  printf 'E25: the inventory of the %s profile fails (message above).\n' "$profile"
  exit 1
}
[ -n "$inventory" ] || {
  printf 'E25: the inventory of the %s profile is empty: nothing to compare with.\n' "$profile"
  exit 1
}

digest_pattern='@(sha256:[0-9a-f]{64})$'
inventory_digests=""
inventory_tagged=""
inventory_built=""
while IFS= read -r ref; do
  [ -n "$ref" ] || continue
  without_digest="${ref%@*}"
  if [[ $ref =~ $digest_pattern ]]; then
    inventory_digests="$inventory_digests"$'\n'"${BASH_REMATCH[1]}"
  fi
  case "$without_digest" in
    "$IMAGES_BUILT_HOST"/*) inventory_built="$inventory_built"$'\n'"${without_digest%%:*}" ;;
    *) inventory_tagged="$inventory_tagged"$'\n'"$without_digest" ;;
  esac
done <<<"$inventory"

in_list() {
  grep -F -x -q -e "$1" <<<"$2"
}

tag_length="$(images_tag_length)"
[[ $tag_length =~ ^[0-9]+$ ]] || {
  printf 'E25: local/scripts/app.sh has no TAG_LENGTH: the tag of a built image cannot be checked.\n'
  exit 1
}

# built_image_ok NAME: a built image that the cluster runs is the one that the
# engine holds under that name. Prints the failure, if any, and returns 1.
built_image_ok() {
  local name="$1" repository tag id
  repository="${name%:*}"
  tag="${name##*:}"
  if [ "$repository" = "$name" ] || [[ $tag == */* ]]; then
    printf '%s names no tag' "$name"
    return 1
  fi
  if ! in_list "$repository" "$inventory_built"; then
    printf '%s is not an image that the inventory of the %s profile builds' "$repository" "$profile"
    return 1
  fi
  id="$(docker image inspect --format '{{.Id}}' "$name" 2>/dev/null)" || id=""
  if [ -z "$id" ]; then
    printf 'the engine holds no image %s' "$name"
    return 1
  fi
  id="${id#sha256:}"
  if [ "${#tag}" -ne "$tag_length" ] || [ "${id:0:$tag_length}" != "$tag" ]; then
    printf 'the tag of %s is not the first %s characters of the ID of the image that the engine holds under that name (%s)' \
      "$name" "$tag_length" "${id:0:$tag_length}"
    return 1
  fi
}

records="$(images_pod_records)" || {
  printf 'E25: kubectl could not list the pods of the cluster: is the environment started (task up)?\n'
  exit 1
}
[ -n "$records" ] || {
  printf 'E25: no container in the cluster: an empty list proves nothing, the environment is not started.\n'
  exit 1
}

checked=0
skipped=0
while IFS='|' read -r pod container phase image image_id; do
  [ -n "$pod" ] || continue
  where="$pod, container $container"
  case "$phase" in
    Running | Succeeded) ;;
    *)
      skipped=$((skipped + 1))
      continue
      ;;
  esac
  checked=$((checked + 1))
  if [ -z "$image_id" ]; then
    images_fail "$where: runs $image, which has no resolved image (imageID is empty)"
    continue
  fi
  case "$image_id" in
    docker.io/library/import-*@sha256:* | sha256:*)
      case "${image%@*}" in
        "$IMAGES_BUILT_HOST"/*)
          if ! reason="$(built_image_ok "${image%@*}")"; then
            images_fail "$where: $reason"
          fi
          ;;
        *)
          if ! in_list "${image%@*}" "$inventory_tagged"; then
            images_fail "$where: ${image%@*} is an image that the node holds by name, and the inventory of the $profile profile lists no such repository and tag (local/security/unlisted-images)"
          fi
          ;;
      esac
      ;;
    *@sha256:*)
      if ! in_list "sha256:${image_id##*@sha256:}" "$inventory_digests"; then
        images_fail "$where: runs $image_id, whose digest is not in the inventory of the $profile profile ($image in the spec)"
      fi
      ;;
    *) images_fail "$where: the imageID \"$image_id\" of $image is not a form that this check knows" ;;
  esac
done <<<"$records"
[ "$checked" -gt 0 ] || images_fail "no pod runs or ended: the $skipped other(s) were not read, and an empty list proves nothing"

engine=0
for label in "$IMAGES_NODE_LABEL" "$IMAGES_MIRROR_LABEL"; do
  ids="$(docker container ls --filter "label=$label" --format '{{.ID}}')" || {
    images_fail "docker could not list the containers with the label $label"
    continue
  }
  while IFS= read -r id; do
    [ -n "$id" ] || continue
    engine=$((engine + 1))
    info="$(docker container inspect --format '{{.Name}} {{.Config.Image}} {{.Image}}' "$id" 2>/dev/null)" || info=""
    read -r name configured image_id <<<"$info"
    if [ -z "$configured" ] || [ -z "$image_id" ]; then
      images_fail "engine, container $id: docker could not say which image it runs"
      continue
    fi
    if ! [[ $configured =~ $digest_pattern ]]; then
      images_fail "engine, container $name: runs $configured, which names no digest"
      continue
    fi
    digest="${BASH_REMATCH[1]}"
    if ! in_list "$digest" "$inventory_digests"; then
      images_fail "engine, container $name: runs $configured, whose digest is not in the inventory of the $profile profile"
      continue
    fi
    repo_digests="$(docker image inspect --format '{{json .RepoDigests}}' "$image_id" 2>/dev/null)" || repo_digests=""
    case "$repo_digests" in
      *"@$digest"*) ;;
      *) images_fail "engine, container $name: the image it runs ($image_id) is not the one of $configured, whose digest the engine does not know for it" ;;
    esac
  done <<<"$ids"
done
[ "$engine" -gt 0 ] || images_fail "no container of the project on the engine (the kind nodes and the mirror): an empty list proves nothing"

printf 'note: %s container(s) of the cluster (%s of pods not read) and %s of the engine checked against the inventory of the %s profile.\n' \
  "$checked" "$skipped" "$engine" "$profile"
images_finish
