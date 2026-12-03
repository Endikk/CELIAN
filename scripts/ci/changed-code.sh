#!/usr/bin/env bash
# Tells whether a pull request changes more than documentation. Reads the
# paths it changes on stdin, one per line, and prints code=true or code=false
# (the line goes to $GITHUB_OUTPUT in the job changes of
# .github/workflows/golden-saas-b2b.yml and of .github/workflows/blueprint-matrix.yml).
# The tests on kind and the parts of the matrix are skipped for code=false: the
# required jobs e2e-lite and blueprint-matrix still run and pass in seconds, since
# a required check that a filter skips would stay pending (research RS-17).
#
# Documentation is everything under docs/ or specs/, and every *.md file, but
# golden/saas-b2b/README.md, which S18 reads, and every file of
# blueprints/saas-b2b/, which the blueprint renders into a project (E19-4): a
# change there is a change of code.
# Anything else is code, the workflow itself included. With no path at all, the
# diff could not be read: code=true.
#
# Usage: git diff --name-only --no-renames A B | bash scripts/ci/changed-code.sh
set -euo pipefail

code=false
seen=false
while IFS= read -r path || [ -n "$path" ]; do
  [ -n "$path" ] || continue
  seen=true
  case "$path" in
    golden/saas-b2b/README.md | blueprints/saas-b2b/*) code=true ;;
    docs/* | specs/* | *.md) ;;
    *) code=true ;;
  esac
done

if [ "$seen" = false ]; then
  code=true
fi
printf 'code=%s\n' "$code"
