#!/usr/bin/env bash
# control: P09
# carries: FR-016; ADR-011, condition 11; tasks.md, gap E10-13 (relecture de sécurité de la PR #91)
#
# offline_cut (local/tests/offline/lib/offline.sh) cuts the registries by
# writing three kinds of files of the golden repo. It must only ever write in
# the copy that the test made: it refuses, and changes nothing, when E2E_ROOT
# is not under the work folder, when the work folder is unset (an empty prefix
# would match every path), and when the work folder is the root itself. In the
# copy it writes the dead end into hosts.toml, _default and the configuration
# of zot. The tools that lib/e2e.sh asks for are replaced by empty scripts:
# nothing runs on the engine.
set -uo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)"
failures=0
cases=0
fail() {
  failures=$((failures + 1))
  printf 'FAIL: %s\n' "$1"
}

work="$(mktemp -d)" || exit 2
trap 'rm -rf "${work:?}"' EXIT
mkdir "$work/bin" "$work/scratch"
for tool in task docker kind kubectl; do
  printf '#!/bin/sh\nexit 0\n' >"$work/bin/$tool"
  chmod 755 "$work/bin/$tool"
done

# fingerprint ROOT: the three kinds of files that the cut writes.
fingerprint() {
  (CDPATH='' cd -- "$1" && cat local/mirror/zot/config.json local/mirror/certs.d/*/hosts.toml | cksum)
}

# run_cut OFFLINE_WORK E2E_ROOT: calls offline_cut in a subshell, sets STATUS.
run_cut() {
  STATUS=0
  (
    export PATH="$work/bin:$PATH"
    # shellcheck disable=SC1091 # offline.sh is checked on its own
    . "$root/local/tests/offline/lib/offline.sh"
    export OFFLINE_WORK="$1"
    export E2E_ROOT="$2"
    offline_cut
  ) >"$work/out" 2>&1 || STATUS=$?
}

before="$(fingerprint "$root")"

cases=$((cases + 1))
run_cut "$work/scratch" "$root"
[ "$STATUS" -ne 0 ] || fail "offline_cut accepts a root outside the work folder"
[ "$(fingerprint "$root")" = "$before" ] || fail "offline_cut wrote in the real tree"

cases=$((cases + 1))
run_cut "" "$root"
[ "$STATUS" -ne 0 ] || fail "offline_cut accepts an empty work folder"
[ "$(fingerprint "$root")" = "$before" ] || fail "offline_cut wrote in the real tree with an empty work folder"

cases=$((cases + 1))
run_cut "$root" "$root"
[ "$STATUS" -ne 0 ] || fail "offline_cut accepts the root as its own work folder"
[ "$(fingerprint "$root")" = "$before" ] || fail "offline_cut wrote in the real tree when the work folder is the root"

# A neighbour whose name starts like the work folder is not under it.
cases=$((cases + 1))
mkdir "$work/scratch-other"
run_cut "$work/scratch" "$work/scratch-other"
[ "$STATUS" -ne 0 ] || fail "offline_cut accepts a folder that only shares the prefix of the work folder"

# In the copy: it cuts, and the real tree stays as it was.
cases=$((cases + 1))
mkdir "$work/scratch/saas-b2b"
cp -R "$root/local" "$work/scratch/saas-b2b/local"
run_cut "$work/scratch" "$work/scratch/saas-b2b"
if [ "$STATUS" -ne 0 ]; then
  fail "offline_cut fails in the copy: $(cat "$work/out")"
else
  grep -q '^server = "https://127.0.0.1:9"' "$work/scratch/saas-b2b/local/mirror/certs.d/docker.io/hosts.toml" ||
    fail "the copy has no dead end in the hosts.toml of docker.io"
  [ -f "$work/scratch/saas-b2b/local/mirror/certs.d/_default/hosts.toml" ] || fail "the copy has no _default/hosts.toml"
  grep -q '"https://127.0.0.1:9"' "$work/scratch/saas-b2b/local/mirror/zot/config.json" ||
    fail "the copy has no dead end in the configuration of zot"
fi
[ "$(fingerprint "$root")" = "$before" ] || fail "offline_cut wrote in the real tree while cutting the copy"

if [ "$failures" -gt 0 ]; then
  printf '%s failure(s) in %s case(s).\n' "$failures" "$cases"
  exit 1
fi
printf 'passed, %s cases.\n' "$cases"
