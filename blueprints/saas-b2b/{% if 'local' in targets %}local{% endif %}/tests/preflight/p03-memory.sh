#!/usr/bin/env bash
# control: P03
# carries: FR-006; ADR-004, condition 6; research RS-08
#
# The memory that the engine declares picks the profile: from 3584 MiB the
# standard, from 2048 MiB the lite, announced, and below that a refusal
# that gives the memory missing (VM of 3.5 and 2.0 GiB, research RS-08 and step 15).
# PROFILE forces a profile under the same checks, and an invalid PROFILE is
# shown without control characters. The standard profile is delivered since
# step 12 of spec 001, with Flux: it is announced and accepted. Simulated binaries only
# (lib/harness.sh).
set -uo pipefail
# shellcheck disable=SC1091 # lib/harness.sh is checked on its own
. "$(dirname "${BASH_SOURCE[0]}")/lib/harness.sh"

run_case "4 GiB: standard, announced and accepted" FAKE_DOCKER_MEM_TOTAL=$((4 * GIB))
expect_ok
expect_output "Profile: standard"
expect_output "the engine declares 4096 MiB"
expect_no_output "not delivered"
expect_no_output "step 12"

run_case "3584 MiB exactly: standard" FAKE_DOCKER_MEM_TOTAL=$((3584 * MIB))
expect_ok
expect_output "Profile: standard"
expect_no_output "not delivered"

run_case "2304 MiB: lite, announced" FAKE_DOCKER_MEM_TOTAL=$((2304 * MIB))
expect_ok
expect_output "Profile: lite"
expect_output "the engine declares 2304 MiB"
expect_output "the standard profile needs 3584 MiB"

run_case "2048 MiB exactly: lite" FAKE_DOCKER_MEM_TOTAL=$((2048 * MIB))
expect_ok
expect_output "Profile: lite"

run_case "1900 MiB: refused, 148 MiB missing" FAKE_DOCKER_MEM_TOTAL=$((1900 * MIB))
expect_refused
expect_output "the container engine declares 1900 MiB"
expect_output "the lite profile needs 2048 MiB"
expect_output "148 MiB more"
expect_output "docs/blueprint.md"

run_case "one byte under 2048 MiB: refused, 1 MiB missing" FAKE_DOCKER_MEM_TOTAL=$((2048 * MIB - 1))
expect_refused
expect_output "1 MiB more"

run_case "PROFILE=lite with 4 GiB: lite" PROFILE=lite FAKE_DOCKER_MEM_TOTAL=$((4 * GIB))
expect_ok
expect_output "Profile: lite, forced by PROFILE"

run_case "PROFILE=lite with 1900 MiB: refused" PROFILE=lite FAKE_DOCKER_MEM_TOTAL=$((1900 * MIB))
expect_refused
expect_output "the lite profile needs 2048 MiB"
expect_output "148 MiB more"

run_case "PROFILE=standard with 2304 MiB: refused, 1280 MiB missing" \
  PROFILE=standard FAKE_DOCKER_MEM_TOTAL=$((2304 * MIB))
expect_refused
expect_output "the standard profile needs 3584 MiB"
expect_output "1280 MiB more"

run_case "PROFILE=standard with 4 GiB: standard, forced" \
  PROFILE=standard FAKE_DOCKER_MEM_TOTAL=$((4 * GIB))
expect_ok
expect_output "Profile: standard, forced by PROFILE"
expect_no_output "not delivered"

run_case "PROFILE empty: chosen by memory" PROFILE= FAKE_DOCKER_MEM_TOTAL=$((2304 * MIB))
expect_ok
expect_output "Profile: lite"

# "preflight.sh profile": the profile alone, for the steps of task up that
# depend on it. Nothing else on the output, and no profile when the checks
# would refuse.
run_case "profile alone, 4 GiB: standard and nothing else" FAKE_DOCKER_MEM_TOTAL=$((4 * GIB)) -- profile
expect_ok
if [ "$OUTPUT" != "standard" ]; then
  fail_case "expected the output \"standard\" and nothing else, got: $OUTPUT"
fi

run_case "profile alone, 2304 MiB: lite and nothing else" FAKE_DOCKER_MEM_TOTAL=$((2304 * MIB)) -- profile
expect_ok
if [ "$OUTPUT" != "lite" ]; then
  fail_case "expected the output \"lite\" and nothing else, got: $OUTPUT"
fi

run_case "profile alone, PROFILE=lite with 4 GiB: lite" PROFILE=lite FAKE_DOCKER_MEM_TOTAL=$((4 * GIB)) -- profile
expect_ok
if [ "$OUTPUT" != "lite" ]; then
  fail_case "expected the output \"lite\" and nothing else, got: $OUTPUT"
fi

run_case "profile alone, 1900 MiB: no profile, a refusal" FAKE_DOCKER_MEM_TOTAL=$((1900 * MIB)) -- profile
expect_refused
expect_no_output "standard"
expect_no_output "Profile:"

run_case "PROFILE=full: refused before any call" PROFILE=full
expect_refused
expect_output "PROFILE=full is not a profile"
expect_output "PROFILE=lite or PROFILE=standard"
expect_not_called docker

# PROFILE comes from outside: shown on one line, without control characters
# (a line feed, ESC and CR each become "?"), and cut after 200 characters.
run_case "PROFILE with a line feed and terminal sequences: shown printable" \
  PROFILE=$'lite\n::error::injected\033[31m\r'
expect_refused
expect_no_control_characters
expect_output "PROFILE=lite?::error::injected?[31m? is not a profile"
expect_not_called docker

long_value="$(printf '%0300d' 0)"
run_case "PROFILE of 300 characters: shown cut after 200" PROFILE="$long_value"
expect_refused
expect_output "PROFILE=${long_value:0:200}... is not a profile"
expect_no_output "${long_value:0:201}"

finish
