#!/usr/bin/env bash
# control: P06
# carries: FR-016; ADR-011, conditions 7 and 11; contracts/task-cli.md
#
# The mirror does not start without the configuration of the project: with
# local/mirror/zot/config.json missing, local/scripts/mirror.sh refuses in
# one sentence that names the file, before any call that changes the engine
# (ADR-011, condition 7). With it, the configuration is mounted read-only at
# the path that serve reads, the command of the image. The image
# comes by tag and digest from ghcr.io/project-zot/zot, the network kind
# exists first (the cluster creates it), and the container or the volume
# named after the mirror is removed or reused only when it is the
# project's: label and image checked (ADR-011, condition 11; E22 plays it
# on kind). Simulated docker only (lib/mirror-harness.sh).
set -uo pipefail
# shellcheck disable=SC1091 # lib/mirror-harness.sh is checked on its own
. "$(dirname "${BASH_SOURCE[0]}")/lib/mirror-harness.sh"

config_mount="--mount type=bind,src=$PROJECT/local/mirror/zot/config.json,dst=/etc/zot/config.json,readonly"

run_mirror_case "configuration missing: refused, nothing created" \
  --without local/mirror/zot/config.json -- up "$MIRROR_TEST_IMAGE"
expect_refused
expect_output "local/mirror/zot/config.json"
expect_output "Nothing was created"
expect_no_change

run_mirror_case "configuration present: mounted read-only where serve reads it" \
  -- up "$MIRROR_TEST_IMAGE"
expect_ok
for part in $config_mount serve /etc/zot/config.json; do
  expect_run_has "$part"
done
expect_output "Mirror: container saas-b2b-mirror"

run_mirror_case "no image given: refused" -- up
expect_refused
expect_output "ghcr.io/project-zot/zot"
expect_no_change

run_mirror_case "image by tag only: refused" -- up "ghcr.io/project-zot/zot:v2.1.23"
expect_refused
expect_output "by tag and digest"
expect_no_change

run_mirror_case "image of another repository: refused" \
  -- up "docker.io/library/registry:3@sha256:9d3de83ac2099e6f4843045b4c9b65b7e8baf40f92d28f54906dee9d4d390fd7"
expect_refused
expect_output "ghcr.io/project-zot/zot"
expect_no_change

run_mirror_case "network kind missing: refused, nothing created" FAKE_KIND_NETWORK=absent \
  -- up "$MIRROR_TEST_IMAGE"
expect_refused
expect_output "network kind"
expect_no_change

run_mirror_case "old mirror of the project: removed, then started again" FAKE_MIRROR_CONTAINER=ours \
  -- up "$MIRROR_TEST_IMAGE"
expect_ok
expect_called "docker container rm --force saas-b2b-mirror"
if ! awk '/^docker container rm /{r=NR} /^docker run /{s=NR} END{exit !(r && s && r < s)}' "$CALLS"; then
  fail_case "the old container must be removed before the new one starts"
fi
expect_output "recreated"
expect_output "image changed"

# E17-2: a second task up keeps a mirror that runs with the image and the
# configuration of this launch, and recreates it, saying why, when either one
# changed or when it does not run on the network kind. A mirror cut in the
# middle of a synchronization loses what it received, which costs a slow
# connection its start.
run_mirror_case "first start of a mirror" -- up "$MIRROR_TEST_IMAGE"
expect_ok
expect_run_has "--label invalid.saas-b2b.role=registry-mirror"
if [ "$(run_line | grep -o -- 'invalid.saas-b2b.launch=[0-9a-f]\{64\}' | wc -l | tr -d ' ')" != 1 ]; then
  fail_case "the mirror carries one label invalid.saas-b2b.launch with a SHA-256: $(run_line)"
fi

rerun_mirror_case "second start, nothing changed: the mirror is kept" -- up "$MIRROR_TEST_IMAGE"
expect_ok
expect_output "Mirror: container saas-b2b-mirror kept"
expect_no_output "recreated"
if [ "$(runs_of_docker)" != 1 ] || [ "$(removals_of_container)" != 0 ]; then
  fail_case "a second start with nothing changed must not remove or start the container: $(runs_of_docker) run(s), $(removals_of_container) removal(s)"
fi

rerun_mirror_case "second start, configuration changed: recreated, and said" \
  --append local/mirror/zot/config.json " " -- up "$MIRROR_TEST_IMAGE"
expect_ok
expect_output "recreated"
expect_output "configuration changed"
if [ "$(runs_of_docker)" != 2 ] || [ "$(removals_of_container)" != 1 ]; then
  fail_case "a changed configuration recreates the container once: $(runs_of_docker) run(s), $(removals_of_container) removal(s)"
fi

run_mirror_case "first start, for an image that changes" -- up "$MIRROR_TEST_IMAGE"
expect_ok
rerun_mirror_case "second start, image changed: recreated, and said" \
  -- up "ghcr.io/project-zot/zot:v2.1.24@sha256:3333333333333333333333333333333333333333333333333333333333333333"
expect_ok
expect_output "recreated"
expect_output "image changed"
if [ "$(runs_of_docker)" != 2 ] || [ "$(removals_of_container)" != 1 ]; then
  fail_case "a changed image recreates the container once: $(runs_of_docker) run(s), $(removals_of_container) removal(s)"
fi

run_mirror_case "first start, for a mirror that stops" -- up "$MIRROR_TEST_IMAGE"
expect_ok
rerun_mirror_case "second start, mirror stopped: recreated, and said" FAKE_MIRROR_STALE=exited \
  -- up "$MIRROR_TEST_IMAGE"
expect_ok
expect_output "recreated"
expect_output "not running"
if [ "$(runs_of_docker)" != 2 ] || [ "$(removals_of_container)" != 1 ]; then
  fail_case "a stopped mirror is recreated once: $(runs_of_docker) run(s), $(removals_of_container) removal(s)"
fi

run_mirror_case "first start, for a mirror on another network" -- up "$MIRROR_TEST_IMAGE"
expect_ok
rerun_mirror_case "second start, mirror off the network kind: recreated, and said" FAKE_MIRROR_STALE=other-network \
  -- up "$MIRROR_TEST_IMAGE"
expect_ok
expect_output "recreated"
expect_output "network kind"

run_mirror_case "container of the same name with another label: refused, left alone" \
  FAKE_MIRROR_CONTAINER=foreign-label -- up "$MIRROR_TEST_IMAGE"
expect_refused
expect_output "is not the mirror of this project"
expect_no_change

run_mirror_case "container of the same name with another image: refused, left alone" \
  FAKE_MIRROR_CONTAINER=foreign-image -- up "$MIRROR_TEST_IMAGE"
expect_refused
expect_output "is not the mirror of this project"
expect_no_change

run_mirror_case "volume of the same name without the label: refused" FAKE_MIRROR_VOLUME=foreign \
  -- up "$MIRROR_TEST_IMAGE"
expect_refused
expect_output "volume saas-b2b-mirror"
expect_no_change

run_mirror_case "volume of the project: reused, not created again" FAKE_MIRROR_VOLUME=ours \
  -- up "$MIRROR_TEST_IMAGE"
expect_ok
if grep -q '^docker volume create ' "$CALLS"; then
  fail_case "the volume of the project must be reused"
fi

run_mirror_case "mirror that stops at start: refused with its last log lines" FAKE_MIRROR_HEALTH=exited \
  -- up "$MIRROR_TEST_IMAGE"
expect_refused
expect_output "simulated log line of the mirror"

run_mirror_case "mirror that cannot write its volume: refused, the way out named" FAKE_MIRROR_LOG=permission \
  -- up "$MIRROR_TEST_IMAGE"
expect_refused
expect_output "cannot write its volume"
expect_output "permission denied"
expect_output "task mirror:purge"

run_mirror_case "size, volume with images: no warning" FAKE_MIRROR_VOLUME=ours -- size
expect_ok
expect_output "Mirror volume saas-b2b-mirror: 12.5MB."
expect_no_output "Warning"

run_mirror_case "size, empty volume: warns, does not stop" FAKE_MIRROR_VOLUME=ours FAKE_MIRROR_SIZE=0B -- size
expect_ok
expect_output "Mirror volume saas-b2b-mirror: 0B."
expect_output "Warning: the mirror volume saas-b2b-mirror is empty"
expect_output "A restart without a network would fail"

run_mirror_case "unknown command: refused" -- start "$MIRROR_TEST_IMAGE"
expect_refused
expect_no_change

# mirror.sh check: the same checks as up, before the cluster exists, so task up
# refuses at once and not after 30 to 75 s of cluster creation. It creates
# nothing, removes nothing, and leaves the network to up: kind creates it.
run_mirror_case "check, nothing in the way: passes before the network exists" FAKE_KIND_NETWORK=absent \
  -- check "$MIRROR_TEST_IMAGE"
expect_ok
expect_no_change
expect_not_called "docker network"

run_mirror_case "check, old mirror of the project: passes, removes nothing" FAKE_MIRROR_CONTAINER=ours \
  -- check "$MIRROR_TEST_IMAGE"
expect_ok
expect_no_change

run_mirror_case "check, foreign container: refused before the cluster, network not read" \
  FAKE_MIRROR_CONTAINER=foreign-label FAKE_KIND_NETWORK=absent -- check "$MIRROR_TEST_IMAGE"
expect_refused
expect_output "is not the mirror of this project"
expect_output "Nothing was created"
expect_no_change
expect_not_called "docker network"

run_mirror_case "check, container of another image: refused" FAKE_MIRROR_CONTAINER=foreign-image \
  -- check "$MIRROR_TEST_IMAGE"
expect_refused
expect_output "is not the mirror of this project"
expect_no_change

run_mirror_case "check, volume without the label: refused" FAKE_MIRROR_VOLUME=foreign \
  -- check "$MIRROR_TEST_IMAGE"
expect_refused
expect_output "volume saas-b2b-mirror"
expect_no_change

run_mirror_case "check, configuration missing: refused" --without local/mirror/zot/config.json \
  -- check "$MIRROR_TEST_IMAGE"
expect_refused
expect_output "local/mirror/zot/config.json"
expect_no_change

run_mirror_case "check, image by tag only: refused" -- check "ghcr.io/project-zot/zot:v2.1.23"
expect_refused
expect_output "by tag and digest"
expect_no_change

finish
