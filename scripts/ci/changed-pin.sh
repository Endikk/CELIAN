#!/usr/bin/env bash
# Tells whether a pull request changes the pin of the plugin,
# apps/plugin/celian.pin, the commit of the CLI that the plugin installs. Reads
# the paths it changes on stdin, one per line, and prints pin=true or
# pin=false (the line goes to $GITHUB_OUTPUT in the job changes of
# .github/workflows/blueprint-matrix.yml). The verdict of the matrix then
# refuses a light run: the pull request of the pin carries the label ci:full,
# so that it plays the whole matrix (S45-4; F1, verdict of [SECU] of
# 2026-12-09). With no path at all, the diff could not be read: pin=true, the
# safe answer.
#
# Usage: git diff --name-only --no-renames A B | bash scripts/ci/changed-pin.sh
set -euo pipefail

readonly PIN_FILE="apps/plugin/celian.pin"

pin=false
seen=false
while IFS= read -r path || [ -n "$path" ]; do
  [ -n "$path" ] || continue
  seen=true
  [ "$path" != "$PIN_FILE" ] || pin=true
done

if [ "$seen" = false ]; then
  pin=true
fi
printf 'pin=%s\n' "$pin"
