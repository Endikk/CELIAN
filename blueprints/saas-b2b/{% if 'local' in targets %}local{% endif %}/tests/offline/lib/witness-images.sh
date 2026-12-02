# shellcheck shell=bash
# shellcheck disable=SC2034 # the OFFLINE_ values are read by the tests that source lib/offline.sh
# The images of the witness pods of the tests without a public registry, kept
# apart so that lib/offline.sh can be a template without a digest (RS-02).
# Sourced by lib/offline.sh, never run on its own.
#
# The pods that prove the cut: images of registries that exist, which no cache
# holds, by digest (BENCH-010, tests/bench/bench-010/witness.yaml, read on
# 2026-11-20). Offline, each pull fails, and the error names the dead end.
OFFLINE_WITNESS_DOCKER="docker.io/library/hello-world:latest@sha256:1e4c05b897a751332ce85c7e9449da2d93514ea2dea6dbb0e2753c9e949b2bfa"
OFFLINE_WITNESS_QUAY="quay.io/prometheus/busybox:latest@sha256:7379672d53c28113469275f2eb48adffa19954f39f8ef20c1e2992278f658e6c"
