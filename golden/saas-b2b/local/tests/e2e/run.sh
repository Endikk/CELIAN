#!/usr/bin/env bash
# Runs the tests on kind of the current profile, in order, then removes the
# cluster and the mirror container (contracts/task-cli.md, `task test:e2e`:
# "cluster créé et supprimé"). Called by `task test:e2e`, locally and in the
# jobs e2e-lite and e2e-standard of CELIAN. PROFILE comes from the environment,
# lite or standard (step 12 of spec 001 delivered the standard profile); E14
# and E15 read the profile that task up announces, and E15 stops at once on lite.
#
# It refuses to start when the cluster, the mirror container or the mirror
# volume of the project already exist: it would remove what it did not create.
# The CI runner is new and has none of them.
#
# The tests get a HOME of their own, so that the kubeconfig of the project
# and the decoys of E24 never touch the user's ~/.kube. DOCKER_CONFIG keeps
# the configuration directory of the docker CLI, and with it the current
# context (docker reference, environment variables). Each test removes what
# it created besides the tasks: decoy containers and volumes of E22 and E08.
#
# What stays on the machine afterwards: the mirror volume when the last test
# left it, the node image and the zot image in the cache of the engine.
set -uo pipefail

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(CDPATH='' cd -- "$here/../../.." && pwd)"

# The tests, in four parts. Each part creates its own cluster, so that the job
# e2e-lite of CELIAN runs them side by side on four runners (tasks.md, ECI-1);
# without E2E_PART, all four run one after the other, in this order. Every
# test starts with task up (or task down), so none needs what the one before
# it leaves; S34 checks that each test is in exactly one part. The order inside
# a part matters: E24 starts the environment with a decoy kubeconfig set; E01
# removes the cluster, starts it again and checks what a user tries next; E05,
# E12, E13 and E29 work on that environment (E29 reads Keycloak, which only the
# standard profile runs); E02 changes the password of the cache,
# and task up draws a new one; E09, E17 and E18 run task up on a kept cluster;
# E11 reads the pods; E14 and E15 read the components and the rights of Flux; E31
# sends a mail through Mailpit, in standard only; E32 plays the guided tour of the
# README (task access, and a mail that Keycloak sends to Mailpit in standard); E06
# reads the repository; E07 reloads the API and the
# front with changed sources; E21 breaks the environment and ends with task
# down; E30 starts a lite cluster, then the standard profile on it (standard
# series only) and ends with task down; E04 starts two new environments; E22 ends with a cluster that task down
# removed; E08 runs task app:down, ends with task down and task mirror:purge.
# The tests alone took 369, 255, 195 and 156 s in the run 46526621629 of
# CELIAN (2026-11-30), one cluster for all; a part adds its first task up.
part_a="e24-decoy-kubeconfig.sh e19-kubeconfig.sh e01-up-from-scratch.sh e03-loopback.sh e05-secrets-kept.sh e12-postgres.sh e13-cache-auth.sh e29-identity.sh"
part_b="e02-note-cache.sh e09-warm-no-pull.sh e17-durations.sh e18-warm-under-90s.sh e11-running-images.sh e14-profile-components.sh e15-flux-rights.sh e31-mail.sh e32-guided-tour.sh e33-api-token.sh e06-secrets-not-in-repo.sh e07-reload.sh"
part_c="e21-volume-without-secrets.sh e30-lite-to-standard.sh e04-secrets-fresh.sh"
part_d="e22-foreign-container.sh e08-down.sh"

case "${E2E_PART:-}" in
  "") tests="$part_a $part_b $part_c $part_d" ;;
  a) tests="$part_a" ;;
  b) tests="$part_b" ;;
  c) tests="$part_c" ;;
  d) tests="$part_d" ;;
  *)
    printf 'task test:e2e: unknown E2E_PART "%s": a, b, c or d, or none for all the tests. Nothing was started.\n' "$E2E_PART" >&2
    exit 2
    ;;
esac

# Before anything else but the choice of the part: no sandbox, no cleanup
# trap, no call that changes the engine. The tests remove what they find under
# the names of the development environment, so they never start over it
# (lib/guard.sh; P07).
# shellcheck disable=SC1091 # lib/guard.sh is checked on its own
. "$here/lib/guard.sh"
e2e_guard || exit 1

export DOCKER_CONFIG="${DOCKER_CONFIG:-${HOME:?}/.docker}"
sandbox_home="$(mktemp -d)" || exit 2
export HOME="$sandbox_home"
export E2E_SANDBOX_HOME=1
unset KUBECONFIG

cleanup() {
  printf 'Cleanup: task down.\n'
  (CDPATH='' cd -- "$root" && task down) || printf 'Cleanup: task down failed; check kind get clusters and docker ps.\n'
  rm -rf "${sandbox_home:?}"
}
trap cleanup EXIT

failed=""
start="$SECONDS"
for test in $tests; do
  printf '== %s\n' "$test"
  test_start="$SECONDS"
  if bash "$here/$test"; then
    printf '== %s passed in %s s\n' "$test" "$((SECONDS - test_start))"
  else
    printf '== %s FAILED in %s s\n' "$test" "$((SECONDS - test_start))"
    failed="$failed $test"
  fi
done

# The image checks, `task test:images` (E25 to E27; spec 001, T122, T123, T146),
# once per run: at the end of part a, or after all the tests when no part is
# given. They need the complete environment: task up starts it again (warm, the
# cluster of the tests is still there unless the last test took it down), then
# the task reads the pods, the engine and the images that run. Part a, because
# its tests end on task up with every component of the profile in place, and
# because it does not rebuild the images with changed sources (E07, part b) nor
# end on task down (parts c and d). The SBOM go to IMAGES_SBOM_DIR, which the CI
# keeps as an artifact. The cluster is removed by the cleanup below, after.
images_part="a"
if [ -z "${E2E_PART:-}" ] || [ "${E2E_PART:-}" = "$images_part" ]; then
  printf '== task test:images\n'
  images_start="$SECONDS"
  if images_up="$(CDPATH='' cd -- "$root" && task up 2>&1)"; then
    if (CDPATH='' cd -- "$root" && task test:images); then
      printf '== task test:images passed in %s s\n' "$((SECONDS - images_start))"
    else
      printf '== task test:images FAILED in %s s\n' "$((SECONDS - images_start))"
      failed="$failed test:images"
    fi
  else
    printf '%s\n' "$images_up"
    printf '== task up before task test:images FAILED in %s s\n' "$((SECONDS - images_start))"
    failed="$failed up-before-test:images"
  fi
fi

printf 'Tests on kind: %s s in all.\n' "$((SECONDS - start))"
if [ -n "$failed" ]; then
  printf 'Failed:%s\n' "$failed"
  exit 1
fi
printf 'All the tests on kind passed.\n'
