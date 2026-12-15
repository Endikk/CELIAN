#!/usr/bin/env bash
# control: S40
# carries: FR-011, FR-012; ADR-008, conditions 2, 3 and 10; ADR-007, condition 2; ADR-015, condition 7; constitution, principles I and X; spec 001, T165
#
# The plan tests of the gcp layer, gcp/envs/prod/tests/*.tftest.hcl, run without any
# Google Cloud account: every provider is mocked and every run is a plan
# (OpenTofu 1.13, tofu test page, read on 2026-12-01). Its parts:
# - the files of the tests folder: no run may apply, and none may leave its
#   command out, which makes it an apply; no real provider block. Each failing
#   case of gcp/tests/static/s40-cases/ must be refused, with the message its
#   "# expect:" line gives;
# - `tofu test` on the root, in an emptied environment, as S14 does: PATH and
#   a temporary HOME only, backend off, lock read-only;
# - a copy of the root and its modules where each value that a key assertion of plan.tftest.hcl
#   guards is turned over: `tofu test` must fail, and name every assertion by
#   its message. A test that cannot fail proves nothing;
# - a copy of the layer per value written in place of the availability that
#   the environment root derives from var.load: `tofu test` must fail, by the
#   message of the root run that reads it (S55-1);
# - the import blocks of imports.tf.example (T166): the root validates with
#   them active, and fails when one address is wrong.
#
# What the tests prove and what they do not: gcp/README.md, "Ce que les tests
# prouvent". Principle X: nothing here plans or applies against a project.
set -euo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)"
CDPATH='' cd -- "$root"
# shellcheck disable=SC1091 # sourced file, checked on its own
. tests/tools/need-tool.sh || exit 1

dir="gcp/envs/prod"
modules_dir="gcp/modules"
tests="$dir/tests"
cases="gcp/tests/static/s40-cases"
problems=0

need_tool tofu "run tests/tools/install.sh <dir>, then put <dir> on PATH."

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/home" "$work/data"

# The copy that mutate() changes. check_root_availability() sets its own.
copy_dir="$work/copy"

# Runs its arguments with PATH, a temporary HOME and the data directory only.
sandboxed() {
  env -i PATH="$PATH" HOME="$work/home" TF_DATA_DIR="$work/data" TF_IN_AUTOMATION=1 "$@"
}

# Value of the "# <key>: <value>" line of file $2, in its first lines.
header_value() {
  awk -v key="# $1: " \
    'NR > 10 { exit } index($0, key) == 1 { print substr($0, length(key) + 1); exit }' "$2"
}

# One line per fault of the test files given as arguments: a run that applies,
# a run without `command` (the default is apply), a real provider block.
# Comments are left out, so that a header can name what it forbids.
test_file_findings() {
  local file
  for file in "$@"; do
    [ -f "$file" ] || continue
    awk -v file="$file" '
      {
        line = $0
        sub(/(^|[ \t])(#|\/\/).*$/, "", line)
      }
      line ~ /^[ \t]*run[ \t]+"/ {
        if (inrun && !planned) {
          printf "%s: a run has no command = plan, and the default command is apply\n", file
        }
        inrun = 1
        planned = 0
      }
      line ~ /^[ \t]*command[ \t]*=[ \t]*apply/ {
        printf "%s:%d: command = apply, which creates what it plans; the tests only plan\n", file, FNR
      }
      line ~ /^[ \t]*command[ \t]*=[ \t]*plan/ { planned = 1 }
      line ~ /^[ \t]*provider[ \t]+"/ {
        printf "%s:%d: a real provider block; every provider of a test is a mock_provider\n", file, FNR
      }
      END {
        if (inrun && !planned) {
          printf "%s: a run has no command = plan, and the default command is apply\n", file
        }
      }
    ' "$file"
  done
}

check_test_files() {
  local root="$1" out found=0 file
  for file in "$root"/*.tftest.hcl "$root/tests"/*.tftest.hcl "$root"/*.tftest.json "$root/tests"/*.tftest.json; do
    [ -f "$file" ] || continue
    found=$((found + 1))
  done
  if [ "$found" -eq 0 ]; then
    echo "$root/tests holds no .tftest.hcl file: the plan tests of the gcp root are missing (T165)." >&2
    problems=$((problems + 1))
    return 0
  fi
  out="$(test_file_findings "$root"/*.tftest.hcl "$root/tests"/*.tftest.hcl)"
  if [ -n "$out" ]; then
    printf '%s\n' "$out" >&2
    echo "S40: the tests of the gcp root only plan, against mocked providers (principle X)." >&2
    problems=$((problems + 1))
  fi
  if compgen -G "$root/*.tftest.json" >/dev/null || compgen -G "$root/tests/*.tftest.json" >/dev/null; then
    echo "S40: $root holds a .tftest.json file, which this control does not read; write the tests in HCL." >&2
    problems=$((problems + 1))
  fi
}

# `tofu test` also reads the test files that sit in the root itself, next to
# the .tf files. A test file there that applies must be refused as well: the
# copy gets one, and the check must name it.
check_root_level_case() {
  local copy="$work/rootlevel" out
  mkdir -p "$copy/tests"
  cp "$tests"/*.tftest.hcl "$copy/tests/"
  cp "$cases/apply-explicit.tftest.hcl" "$copy/apply-at-root.tftest.hcl"
  out="$(check_test_files "$copy" 2>&1)"
  if ! printf '%s\n' "$out" | grep -F -q -e "apply-at-root.tftest.hcl"; then
    echo "S40: a test file that applies, at the root of the module, is not refused: tofu test would run it." >&2
    problems=$((problems + 1))
  fi
  return 0
}

# Each failing case is refused, by a message that holds its "# expect:" text.
check_cases() {
  local case_file expect out found=0
  for case_file in "$cases"/*.tftest.hcl; do
    [ -f "$case_file" ] || continue
    found=$((found + 1))
    expect="$(header_value expect "$case_file")"
    out="$(test_file_findings "$case_file")"
    if [ -z "$out" ]; then
      echo "$case_file: accepted, yet it is a failing case: $expect" >&2
      problems=$((problems + 1))
    elif ! printf '%s\n' "$out" | grep -F -q -e "$expect"; then
      echo "$case_file: refused, but no message holds: $expect" >&2
      printf '%s\n' "$out" >&2
      problems=$((problems + 1))
    fi
  done
  if [ "$found" -eq 0 ]; then
    echo "$cases holds no failing case." >&2
    problems=$((problems + 1))
  fi
}

# Copies the root, its modules and platform.yaml under $1, at the same
# relative paths, without the init directory of the root.
copy_layer() {
  mkdir -p "$1/$dir" "$1/$modules_dir"
  cp -R "$dir"/. "$1/$dir/"
  cp -R "$modules_dir"/. "$1/$modules_dir/"
  rm -rf "$1/$dir/.terraform"
  cp platform.yaml "$1/platform.yaml"
}

# Turns a value of the copy $copy_dir over. $1 file, $2 the line to find (an
# extended regular expression), $3 its replacement. A pattern that no longer
# matches fails the control: a renamed value must not leave its guard untested.
mutate() {
  local file="$copy_dir/gcp/$1" before
  before="$(cat "$file")"
  # "@" delimits the expression: the patterns hold "|" and "#".
  sed -E -i.bak -e "s@$2@$3@" "$file"
  rm -f "$file.bak"
  if [ "$before" = "$(cat "$file")" ]; then
    echo "S40: the pattern '$2' no longer matches in gcp/$1; update the case, the test it guards is no longer proven." >&2
    problems=$((problems + 1))
  fi
}

# Every assertion that guards one of the mutated values must fail, by its own
# message: the text of each error_message below is read in plan.tftest.hcl.
expected_failures=(
  "must refuse unencrypted connections"
  "must have no public IPv4 address"
  "must grow up to the limit of the variable"
  "must require a token"
  "must serve TLS"
  "A secret version must not use secret_data"
  "The nodes of the cluster must be private"
  "Each secret must have one replica, in the region of the cluster"
  "must be readable by the Workload Identity principal of the application only"
  "No API may be disabled at destroy"
  "The cluster must have deletion protection on by default"
  "The quota preference must never ignore the usage check"
  "A large load must give Cloud SQL high availability"
)

check_mutations() {
  local out status=0 message
  copy_layer "$copy_dir"

  # Paths relative to gcp/. A pattern turns over every line it matches in its
  # file: the secrets module holds db-auth and cache-auth together.
  mutate modules/database/main.tf 'ssl_mode( *)= "ENCRYPTED_ONLY"' 'ssl_mode\1= "ALLOW_UNENCRYPTED_AND_ENCRYPTED"'
  mutate modules/database/main.tf 'ipv4_enabled( *)= false' 'ipv4_enabled\1= true'
  mutate modules/database/main.tf 'disk_autoresize_limit( *)= var\.database_disk_autoresize_limit_gb' 'disk_autoresize_limit\1= 0'
  mutate modules/database/main.tf 'availability_type( *)= var\.availability_type' 'availability_type\1= "ZONAL"'
  mutate modules/cache/main.tf 'authorization_mode( *)= "TOKEN_AUTH"' 'authorization_mode\1= "AUTH_DISABLED"'
  mutate modules/cache/main.tf 'transit_encryption_mode( *)= "SERVER_AUTHENTICATION"' 'transit_encryption_mode\1= "TRANSIT_ENCRYPTION_DISABLED"'
  # Plain secret_data in place of the write-only attribute: the value would be
  # stored in the state. The provider refuses both together, so the version
  # lines go too.
  mutate modules/secrets/main.tf 'secret_data_wo( *)= (var\.db_username|var\.db_password)' 'secret_data\1= "plain"'
  mutate modules/secrets/main.tf 'secret_data_wo_version = 1' '# version removed'
  mutate modules/gke/main.tf 'enable_private_nodes( *)= true' 'enable_private_nodes\1= false'
  mutate modules/secrets/main.tf 'location( *)= var\.region' 'location\1= "us-central1"'
  mutate modules/secrets/main.tf 'roles/secretmanager\.secretAccessor' 'roles/secretmanager.admin'
  mutate envs/prod/apis.tf 'disable_on_destroy( *)= false' 'disable_on_destroy\1= true'
  mutate modules/gke/main.tf 'deletion_protection( *)= var\.deletion_protection' 'deletion_protection\1= false'
  mutate envs/prod/quota.tf 'ignore_safety_checks( *)= "QUOTA_DECREASE_PERCENTAGE_TOO_HIGH"' 'ignore_safety_checks\1= "QUOTA_DECREASE_BELOW_USAGE"'

  # The copy shares the data directory: same lock, same providers.
  if out="$(sandboxed tofu -chdir="$work/copy/$dir" test -no-color 2>&1)"; then
    echo "S40: tofu test passed on a copy of $dir with its guarded values turned over: the assertions do not guard them." >&2
    problems=$((problems + 1))
    return 0
  fi
  for message in "${expected_failures[@]}"; do
    if ! printf '%s\n' "$out" | tr '\n' ' ' | tr -s ' ' | grep -F -q -e "$message"; then
      echo "S40: no assertion failed with '$message' on the turned-over copy; its guard proves nothing." >&2
      status=1
    fi
  done
  if [ "$status" -ne 0 ]; then
    printf '%s\n' "$out" >&2
    problems=$((problems + 1))
  fi
}

# The environment root derives availability_type from var.load (S55-1). Each
# value below is written in place of the derivation, in a copy of its own: the
# copy of check_mutations writes ZONAL into the instance itself, and would hide
# a root that always sends REGIONAL. "<value>|<message of the run that fails>".
root_availability_cases=(
  'REGIONAL|must keep Cloud SQL in a single zone for a small load'
  'ZONAL|must give Cloud SQL high availability for a large load'
)

check_root_availability() {
  local case value message out copy_dir
  for case in "${root_availability_cases[@]}"; do
    value="${case%%|*}"
    message="${case#*|}"
    copy_dir="$work/root-$value"
    copy_layer "$copy_dir"
    mutate envs/prod/main.tf 'availability_type( *)= var\.load == "large" \? "REGIONAL" : "ZONAL"' "availability_type\\1= \"$value\""
    if out="$(sandboxed tofu -chdir="$copy_dir/$dir" test -no-color 2>&1)"; then
      echo "S40: tofu test passed with availability_type = \"$value\" written in $dir/main.tf: no run of the root guards the load." >&2
      problems=$((problems + 1))
    elif ! printf '%s\n' "$out" | tr '\n' ' ' | tr -s ' ' | grep -F -q -e "$message"; then
      printf '%s\n' "$out" >&2
      echo "S40: no assertion failed with '$message' when $dir/main.tf writes availability_type = \"$value\"." >&2
      problems=$((problems + 1))
    fi
  done
}

# The import blocks of gcp/envs/prod/imports.tf.example (T166) are not read by the
# root. Two checks, each shown to bite on a copy that breaks it:
# - `tofu validate` on a copy where the file is renamed imports.tf: the blocks
#   parse and every reference in an id or a for_each exists. Validate does not
#   look at the address of `to`: OpenTofu raises that error at plan time;
# - every address after `to =` names a resource block of the root, read here.
# `tofu test` cannot play the blocks: with an import block active, OpenTofu
# 1.13.9 crashes under mock_provider ("Importing is not supported in testing
# context"), so only a plan against the project shows an import at work.

# One line per address after `to =` in file $1 that is not a resource of the
# root or of the module it names: "<address> is not a resource of <folder>".
# module.<name>.<type>.<name> is read in gcp/modules/<name>/, the underscores
# of the call name written as hyphens (module.config_sync, config-sync/).
import_address_findings() {
  local address type rest name where module
  while IFS= read -r address; do
    [ -n "$address" ] || continue
    where="$dir"
    rest="$address"
    if [ "${rest%%.*}" = "module" ]; then
      rest="${rest#module.}"
      module="${rest%%.*}"
      where="$modules_dir/${module//_/-}"
      rest="${rest#*.}"
    fi
    type="${rest%%.*}"
    rest="${rest#*.}"
    name="${rest%%\[*}"
    if ! grep -q -E -e "^resource[[:space:]]+\"$type\"[[:space:]]+\"$name\"" "$where"/*.tf 2>/dev/null; then
      printf '%s is not a resource of %s\n' "$address" "$where"
    fi
  done < <(sed -n -E -e 's/^[[:space:]]*to[[:space:]]*=[[:space:]]*([a-z0-9_]+\.[a-z0-9_]+[^[:space:]]*).*$/\1/p' "$1")
}

check_imports_example() {
  local example="$dir/imports.tf.example" copy="$work/imports" out
  if [ ! -f "$example" ]; then
    echo "$example is missing: the import blocks of the existing project path are documented there (T166)." >&2
    problems=$((problems + 1))
    return 0
  fi

  out="$(import_address_findings "$example")"
  if [ -n "$out" ]; then
    printf '%s\n' "$out" >&2
    problems=$((problems + 1))
  fi
  sed -E -e 's@google_compute_network\.main\[0\]@google_compute_network.gone[0]@' "$example" >"$work/imports-bad-address.txt"
  if [ -z "$(import_address_findings "$work/imports-bad-address.txt")" ]; then
    echo "S40: an import block aimed at a resource that does not exist is accepted: the address check proves nothing." >&2
    problems=$((problems + 1))
  fi

  mkdir -p "$copy/$dir" "$copy/$modules_dir"
  cp -R "$dir"/. "$copy/$dir/"
  cp -R "$modules_dir"/. "$copy/$modules_dir/"
  cp platform.yaml "$copy/platform.yaml"
  mv "$copy/$dir/imports.tf.example" "$copy/$dir/imports.tf"
  if ! out="$(sandboxed tofu -chdir="$copy/$dir" validate -no-color 2>&1)"; then
    printf '%s\n' "$out" >&2
    echo "S40: the root does not validate with imports.tf.example renamed imports.tf." >&2
    problems=$((problems + 1))
    return 0
  fi
  sed -E -i.bak -e 's@var\.project_id@var.not_declared@' "$copy/$dir/imports.tf"
  rm -f "$copy/$dir/imports.tf.bak"
  if sandboxed tofu -chdir="$copy/$dir" validate -no-color >/dev/null 2>&1; then
    echo "S40: the root validates with an import id that reads an undeclared variable: the validate check proves nothing." >&2
    problems=$((problems + 1))
  fi
}

check_test_files "$dir"
check_root_level_case
check_cases

if [ ! -f "$dir/.terraform.lock.hcl" ]; then
  echo "$dir/.terraform.lock.hcl is missing: the lock is versioned, and the init only reads it (ADR-008, condition 7)." >&2
  exit 1
fi

# The same init as S14: backend off, lock read-only.
if ! sandboxed tofu -chdir="$dir" init -backend=false -lockfile=readonly -input=false -no-color >"$work/init.log" 2>&1; then
  cat "$work/init.log" >&2
  echo "OpenTofu init failed on $dir, backend off and lock read-only." >&2
  exit 1
fi

if ! sandboxed tofu -chdir="$dir" test -no-color >"$work/test.log" 2>&1; then
  cat "$work/test.log" >&2
  echo "S40: tofu test fails on $dir." >&2
  problems=$((problems + 1))
fi

check_mutations
check_root_availability
check_imports_example

if [ "$problems" -gt 0 ]; then
  exit 1
fi
