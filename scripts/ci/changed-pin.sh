#!/usr/bin/env bash
# Tells whether a pull request releases the plugin: it changes the pin,
# apps/plugin/celian.pin, the commit of the CLI that the plugin installs, or
# the manifest apps/plugin/.claude-plugin/plugin.json, whose version every
# release of the plugin changes, pin or not (#176). Reads the paths it changes
# on stdin, one per line, and prints pin=true or pin=false (the line goes to
# $GITHUB_OUTPUT in the job changes of .github/workflows/blueprint-matrix.yml).
# The verdict of the matrix then refuses a light run: the pull request of a
# release carries the label ci:full, so that it plays the whole matrix (S45-4;
# F1, verdict of [SECU] of 2026-12-09). With no path at all, the diff could not
# be read: pin=true, the safe answer.
#
# Usage: git diff --name-only --no-renames A B | bash scripts/ci/changed-pin.sh
set -euo pipefail

readonly PIN_FILE="apps/plugin/celian.pin"
readonly MANIFEST_FILE="apps/plugin/.claude-plugin/plugin.json"

pin=false
seen=false
while IFS= read -r path || [ -n "$path" ]; do
  [ -n "$path" ] || continue
  seen=true
  case "$path" in
    "$PIN_FILE" | "$MANIFEST_FILE") pin=true ;;
  esac
done

if [ "$seen" = false ]; then
  pin=true
fi
printf 'pin=%s\n' "$pin"
