#!/usr/bin/env bash
# Tests of apps/plugin/scripts/celian, the launcher of the CLI in the Claude Code plugin
# (spec 004, T017 and T018; research RS-02; E35-1, E35-2), with no network,
# no Python and no pip. The launcher keeps a full clone of CELIAN at the commit
# of apps/plugin/celian.pin under CLAUDE_PLUGIN_DATA, a venv installed from
# apps/cli/requirements.lock with every hash required, and runs `python -m celian`.
#
# The test lays out a small repository as CELIAN (two commits, then a third),
# and redirects the public address of CELIAN to it with Git's own
# url.<base>.insteadOf, in a Git configuration of the test (GIT_CONFIG_GLOBAL):
# the launcher has no variable that names its source. tests/ci/fakes/plugin/
# python stands in for every interpreter the launcher looks for.
#
# The launcher must:
# - run as the skills run it since step 41, `bash <plugin>/scripts/celian`,
#   from a copy without the executable bit, and find celian.pin one folder
#   up;
# - clone, check out the pinned commit, make the venv, install the lock with
#   --require-hashes --only-binary :all: --no-deps, add the src/ of the CLI of the clone
#   by a .pth file, then run celian with the arguments as given, and show the
#   duration of the call on stderr (FR-018), its stdout left to the CLI;
# - reuse the clone and the venv on the next call, fetch a pinned commit the
#   clone lacks, and make a venv per pinned commit;
# - take the CLI in apps/cli/ of the clone, and in cli/ at a commit before
#   lot 6, such as 1f669375 that celian.pin names;
# - pass the exit code of the CLI through;
# - refuse, with exit 2 and before any clone: a pin that is not one line of 40
#   lowercase hexadecimal characters (short SHA, branch, tag), "unreleased", a
#   missing pin, a CLAUDE_PLUGIN_DATA unset, relative, writable by others or
#   holding a character of category Cc, U+2028 or U+2029, the rule of the
#   CLI for the folder of the tools (S43-4), and a setup already in progress;
# - refuse, with exit 2, a pinned commit absent from CELIAN, a clone that holds
#   changes, a Python older than 3.12, and a failed install, which leaves no
#   ready venv behind;
# - refuse, with exit 2 and without running the CLI, the options that would
#   point it to another commit or other files: --blueprint-ref, --catalog,
#   --schema, --questions, --prerequisites, and their abbreviations;
# - leave standard input to the CLI alone (S37-11): Git, the interpreters,
#   venv and pip read /dev/null, at the call that sets up as at the next
#   ones, so that the answer of `answers --set-stdin` reaches the CLI byte for
#   byte; pip runs with --no-input. tests/ci/fakes/plugin/git stands before
#   Git on the PATH and logs any byte it reads;
# - refuse, with exit 2 and without running the CLI, a clone that holds a file
#   its .gitignore hides, such as a .pyc of __pycache__ (S37-5);
# - pass to Git and to the CLI no GIT_* variable but GIT_CONFIG_GLOBAL,
#   GIT_CONFIG_SYSTEM and GIT_CONFIG_NOSYSTEM, which choose the configuration
#   files of the user, and GIT_TERMINAL_PROMPT set to 0 (S37-5): the stand-ins
#   log the names they get, and GIT_CONFIG_COUNT with core.fsmonitor or
#   GIT_TRACE would leave a file behind; and stop, with exit 2 and without
#   running Git or the CLI, when compgen cannot list them (S39-4);
# - make no folder for the free answers under CLAUDE_PLUGIN_DATA: since S40-1
#   the CLI keeps them beside the answers file, in the working folder, out of
#   ~/.claude/, which Claude Code protects;
# - make CLAUDE_PLUGIN_DATA/tools, closed to other users, name it to the CLI
#   by CELIAN_TOOLS_DIR and put it first on its PATH, and refuse, with exit 2
#   and without running the CLI, that folder writable by others or a link
#   (E43-1), or holding a file that is not one of the seven tools
#   that apps/plugin/data/prerequisites.yaml marks pinned (S43-5).
#
# Usage: bash tests/ci/plugin-bin-test.sh
set -euo pipefail

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(CDPATH='' cd -- "$here/../.." && pwd)"
launcher="$root/apps/plugin/scripts/celian"
fake="$here/fakes/plugin/python"
readonly PUBLIC_URL="https://github.com/Endikk/CELIAN.git"
readonly INTERPRETERS="python3.12 python3.13 python3.14 python3.15 python3"

failures=0
fail() {
  failures=$((failures + 1))
  printf 'FAIL: %s\n' "$1"
}

if [ ! -f "$launcher" ]; then
  fail "apps/plugin/scripts/celian is missing"
  printf '%s failure(s).\n' "$failures"
  exit 1
fi

work="$(mktemp -d)"
trap 'chmod -R u+w "$work" 2>/dev/null || true; rm -rf "$work"' EXIT

# The interpreters: each name a link to the fake, first on the PATH; Git
# behind its stand-in, which runs the real one.
mkdir -p "$work/fakebin" "$work/home"
for name in $INTERPRETERS; do
  ln -s "$fake" "$work/fakebin/$name"
done
real_git="$(command -v git)"
ln -s "$here/fakes/plugin/git" "$work/fakebin/git"
git_dir="$(dirname -- "$real_git")"
run_path="$work/fakebin:$git_dir:/usr/bin:/bin"
# The standard input of the next run, empty unless a case sets it.
stdin_file=/dev/null

# The repository laid out as CELIAN, with three commits.
origin="$work/origin"
commit_all() {
  git -C "$origin" add -A
  git -C "$origin" -c user.name=test -c user.email=test@example.invalid commit -q -m "$1"
  git -C "$origin" rev-parse HEAD
}
mkdir -p "$origin/cli/src/celian"
git -C "$origin" init -q -b main
printf 'pinned==1.0 --hash=sha256:%064d\n' 0 >"$origin/cli/requirements.lock"
printf '"""Stand-in for the package of the CLI."""\n' >"$origin/cli/src/celian/__init__.py"
# The two lines of the .gitignore of CELIAN that hide the bytecode (S37-5).
printf '__pycache__/\n*.py[cod]\n' >"$origin/.gitignore"
first="$(commit_all first)"
printf 'second\n' >"$origin/README.md"
second="$(commit_all second)"

cat >"$work/gitconfig" <<EOF
[url "file://$origin"]
	insteadOf = $PUBLIC_URL
EOF

# plugin_copy DIR PIN: a copy of the plugin whose celian.pin holds PIN, or no
# pin file when PIN is "-". The launcher is copied without the executable bit:
# the skills run it by path with bash (step 41), and nothing says that the
# plugin cache of Claude Code keeps that bit (E35-12).
plugin_copy() {
  rm -rf "$1"
  mkdir -p "$1/scripts"
  cp "$launcher" "$1/scripts/celian"
  chmod 0644 "$1/scripts/celian"
  mkdir -p "$1/data"
  cp "$root/apps/plugin/data/prerequisites.yaml" "$1/data/prerequisites.yaml"
  if [ "$2" != "-" ]; then
    printf '%s\n' "$2" >"$1/celian.pin"
  fi
}

# run PLUGIN DATA [VAR=VALUE...] -- ARGS...: runs the launcher of PLUGIN as
# the skills do, `bash <plugin>/scripts/celian`, with CLAUDE_PLUGIN_DATA=DATA
# ("-" leaves it unset) in a clean environment, its standard input read from
# $stdin_file. Sets code, out (stdout) and err (stderr).
run() {
  local plugin="$1" data="$2" vars=()
  shift 2
  while [ "$#" -gt 0 ] && [ "$1" != "--" ]; do
    vars+=("$1")
    shift
  done
  shift
  [ "$data" = "-" ] || vars+=("CLAUDE_PLUGIN_DATA=$data")
  set +e
  out="$(cd "$work" && env -i HOME="$work/home" PATH="$run_path" \
    GIT_CONFIG_GLOBAL="$work/gitconfig" GIT_CONFIG_NOSYSTEM=1 FAKE_LOG="$work/log" \
    FAKE_REAL_GIT="$real_git" ${vars[@]+"${vars[@]}"} bash "$plugin/scripts/celian" "$@" \
    <"$stdin_file" 2>"$work/stderr")"
  code=$?
  set -e
  err="$(cat "$work/stderr")"
}

# log_since N: the lines of the log after line N.
log_lines() { [ -f "$work/log" ] && wc -l <"$work/log" | tr -d ' ' || echo 0; }
log_since() { [ -f "$work/log" ] && tail -n "+$(($1 + 1))" "$work/log" || true; }

expect_code() {
  [ "$code" = "$2" ] || fail "$1: expected exit $2, got $code; stderr: $err"
}

# --- the first call: clone, venv, lock, CLI ----------------------------------------

plugin="$work/plugin"
data="$work/data"
plugin_copy "$plugin" "$first"
before="$(log_lines)"
run "$plugin" "$data" -- doctor
expect_code "first call" 0
[ "$out" = "fake celian" ] || fail "first call: stdout holds more than the output of the CLI: $out"
repo="$data/repo"
head="$(git -C "$repo" rev-parse HEAD 2>/dev/null || true)"
[ "$head" = "$first" ] || fail "first call: the clone is at \"$head\", not at the pinned commit $first"
[ -z "$(git -C "$repo" status --porcelain --untracked-files=all 2>/dev/null || echo dirty)" ] ||
  fail "first call: the clone differs from the pinned commit"
[ "$(git -C "$repo" rev-list --count HEAD 2>/dev/null || true)" = "1" ] ||
  fail "first call: the clone is not a clone of CELIAN at its first commit"
git -C "$repo" rev-parse --verify --quiet "$second^{commit}" >/dev/null ||
  fail "first call: the clone lacks the later commit $second, so it is not a full clone"
calls="$(log_since "$before")"
venv="$data/venv/$first"
expected="version|$work/fakebin/python3.12
venv|$venv
pip|install|--no-input|--require-hashes|--only-binary|:all:|--no-deps|-r|$repo/cli/requirements.lock
purelib|$venv/bin/python
celian|doctor
pth|$repo/cli/src"
[ "$calls" = "$expected" ] || fail "first call: the calls differ.
expected:
$expected
got:
$calls"
[ -f "$venv/.celian-ready" ] || fail "first call: the venv is not marked ready"
printf '%s\n' "$err" | grep -q -E -e '^celian: doctor: [0-9]+ s$' ||
  fail "first call: no line \"celian: doctor: N s\" on stderr (FR-018): $err"
# S40-1: no folder of the answers under CLAUDE_PLUGIN_DATA, a protected path
# of Claude Code; the CLI keeps it beside the answers file.
{ [ ! -e "$data/answers" ] && [ ! -L "$data/answers" ]; } ||
  fail "first call: the launcher made $data/answers, under ~/.claude/ for Claude Code (S40-1)"

# --- the next call: nothing to set up, arguments passed as given --------------------------

before="$(log_lines)"
run "$plugin" "$data" -- answers celian-answers.yaml "--set=project-description=Une ligne" --pending
expect_code "next call" 0
calls="$(log_since "$before")"
[ "$calls" = "celian|answers|celian-answers.yaml|--set=project-description=Une ligne|--pending
pth|$repo/cli/src" ] || fail "next call: expected one call of the CLI with the arguments as given, got:
$calls"

# --- standard input belongs to the CLI alone (S37-11) ------------------------------------

# shellcheck disable=SC2016 # an answer that a shell must never expand
printf '%s\n' 'Suivi $(touch x) `id` "des" stocks' >"$work/answer"
for label in "call that sets up" "next call"; do
  before="$(log_lines)"
  rm -f "$work/received"
  stdin_file="$work/answer"
  run "$plugin" "$work/data-stdin" FAKE_STDIN_COPY="$work/received" -- \
    answers a.yaml --set-stdin project-description --delimiter "CELIAN_ANSWER_$(printf '%032d' 0)"
  stdin_file=/dev/null
  expect_code "standard input, $label" 0
  cmp -s "$work/answer" "$work/received" 2>/dev/null ||
    fail "standard input, $label: the CLI did not receive the bytes sent"
  eaten="$(log_since "$before" | grep -e '^stdin|' -e '^git-stdin|' || true)"
  [ -z "$eaten" ] || fail "standard input, $label: a command before the CLI read standard input:
$eaten"
done

for code_of_cli in 1 2 3; do
  run "$plugin" "$data" FAKE_CELIAN_CODE="$code_of_cli" -- check proj --json
  expect_code "exit code $code_of_cli of the CLI" "$code_of_cli"
done

# --- options that would point the CLI elsewhere ---------------------------------------------

for args in "generate s d --blueprint-ref $second" "generate s d --blueprint-ref=$second" \
  "update p --blue $second" "validate s --catalog other" "validate s --cat=other" \
  "validate s --schema other.json" "adr-write p --questions q.yaml" "doctor --prerequisites p.yaml"; do
  before="$(log_lines)"
  # shellcheck disable=SC2086 # the words of $args are the arguments
  run "$plugin" "$data" -- $args
  expect_code "option refused: $args" 2
  [ -z "$(log_since "$before")" ] || fail "option refused: $args: the CLI ran"
done

for args in "answers a.yaml --set=project-name=demo --out spec.yaml" "check p --json" \
  "answers a.yaml --github-account someone --pending"; do
  before="$(log_lines)"
  # shellcheck disable=SC2086 # the words of $args are the arguments
  run "$plugin" "$data" -- $args
  expect_code "option allowed: $args" 0
done

# --- a new pin: fetch, check out, new venv ---------------------------------------------------

printf 'third\n' >"$origin/README.md"
third="$(commit_all third)"
plugin_copy "$plugin" "$third"
before="$(log_lines)"
run "$plugin" "$data" -- doctor
expect_code "new pin" 0
[ "$(git -C "$repo" rev-parse HEAD)" = "$third" ] || fail "new pin: the clone is not at $third"
log_since "$before" | grep -q -x -F -e "venv|$data/venv/$third" ||
  fail "new pin: no venv made for the commit $third"

# --- a clone that holds changes ------------------------------------------------------------------

printf 'changed\n' >>"$repo/README.md"
before="$(log_lines)"
run "$plugin" "$data" -- doctor
expect_code "changed clone" 2
[ -z "$(log_since "$before")" ] || fail "changed clone: the CLI ran"
git -C "$repo" checkout -q -- README.md
printf 'planted\n' >"$repo/cli/src/celian/planted.py"
run "$plugin" "$data" -- doctor
expect_code "untracked file in the clone" 2
rm -f "$repo/cli/src/celian/planted.py"
run "$plugin" "$data" -- doctor
expect_code "clone restored" 0
# S37-5: Python loads a .pyc of __pycache__ whose header matches the source,
# and the .gitignore of CELIAN hides it from a plain git status.
for planted in "cli/src/celian/__pycache__/__init__.cpython-312.pyc" "cli/src/celian/loader.pyc"; do
  mkdir -p "$(dirname -- "$repo/$planted")"
  printf 'planted\n' >"$repo/$planted"
  before="$(log_lines)"
  run "$plugin" "$data" -- doctor
  expect_code "ignored file in the clone: $planted" 2
  [ -z "$(log_since "$before")" ] || fail "ignored file in the clone: $planted: the CLI ran"
  printf '%s\n' "$err" | grep -q -F -e "${planted%/*}" ||
    fail "ignored file in the clone: $planted: the message does not name it: $err"
  rm -rf "$repo/cli/src/celian/__pycache__" "$repo/cli/src/celian/loader.pyc"
done
run "$plugin" "$data" -- doctor
expect_code "clone restored after the ignored files" 0

# --- the Git variables that reach Git and the CLI (S37-5) -----------------------------------------

# Each one changes what Git does in the clone when it is kept: a command run
# by git status, a trace file, another repository, a helper for a password.
cat >"$work/fsmonitor-hook" <<EOF
#!/bin/sh
: >"$work/fsmonitor-ran"
exit 1
EOF
chmod +x "$work/fsmonitor-hook"
hostile=(GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor "GIT_CONFIG_VALUE_0=$work/fsmonitor-hook"
  "GIT_TRACE=$work/git-trace" "GIT_DIR=$work/elsewhere" GIT_ASKPASS=/bin/false GIT_SSH_COMMAND=false
  GIT_TERMINAL_PROMPT=1 FAKE_ENV_LOG="$work/env-log")
allowed="GIT_CONFIG_GLOBAL GIT_CONFIG_NOSYSTEM GIT_TERMINAL_PROMPT "
for label in "call that sets up" "next call"; do
  rm -f "$work/env-log"
  run "$plugin" "$work/data-env" "${hostile[@]}" -- doctor
  expect_code "Git variables, $label" 0
  [ ! -e "$work/fsmonitor-ran" ] || fail "Git variables, $label: GIT_CONFIG_COUNT reached Git, which ran core.fsmonitor"
  [ ! -e "$work/git-trace" ] || fail "Git variables, $label: GIT_TRACE reached Git"
  grep -q -e '^git|' "$work/env-log" 2>/dev/null || fail "Git variables, $label: Git did not run"
  grep -q -e '^celian|' "$work/env-log" 2>/dev/null || fail "Git variables, $label: the CLI did not run"
  kept="$(grep -v -x -F -e "git|$allowed|prompt=0" -e "celian|$allowed|prompt=0" "$work/env-log" 2>/dev/null || true)"
  [ -z "$kept" ] || fail "Git variables, $label: other GIT_* than $allowed(prompt 0) reached Git or the CLI:
$kept"
  rm -f "$work/fsmonitor-ran" "$work/git-trace"
done

# --- compgen fails (S39-4) ------------------------------------------------------------------------

# The launcher lists the exported variables by compgen -e. If compgen fails,
# `for name in $(compgen -e)` runs no round and the script goes on, set -e
# or not (seen with Bash 3.2 of macOS): every GIT_* variable would pass. A
# Bash built without programmable completion has no compgen; the test gets
# the same failure from a BASH_ENV, which a non-interactive Bash reads before
# the script, that disables the builtin.
printf 'enable -n compgen\n' >"$work/no-compgen"
rm -f "$work/git-trace"
before="$(log_lines)"
run "$plugin" "$work/data-env" BASH_ENV="$work/no-compgen" "GIT_TRACE=$work/git-trace" -- doctor
expect_code "compgen fails" 2
[ ! -e "$work/git-trace" ] || fail "compgen fails: GIT_TRACE reached Git (S39-4)"
[ -z "$(log_since "$before")" ] || fail "compgen fails: Git or the CLI ran (S39-4)"
rm -f "$work/git-trace"

# --- pins refused before any clone ----------------------------------------------------------------

refuse_pin() {
  local label="$1" pin="$2" fresh="$work/data-$3"
  plugin_copy "$work/plugin-pin" "$pin"
  run "$work/plugin-pin" "$fresh" -- doctor
  expect_code "pin $label" 2
  [ ! -e "$fresh/repo" ] || fail "pin $label: a clone was made"
}
refuse_pin "short SHA" "${first:0:12}" short
refuse_pin "branch" main branch
refuse_pin "tag" v0.1.0 tag
refuse_pin "uppercase SHA" "$(printf '%s' "$first" | tr 'a-f' 'A-F')" upper
refuse_pin "41 characters" "${first}0" long
refuse_pin "two lines" "$first
$second" lines
refuse_pin "empty" "" empty
refuse_pin "unreleased" unreleased unreleased
printf '%s\n' "$err" | grep -q -i -e unreleased -e "no release" ||
  fail "pin unreleased: the message does not say that no release is pinned: $err"
refuse_pin "missing" - missing

plugin_copy "$work/plugin-absent" "$(printf '%040d' 7)"
run "$work/plugin-absent" "$work/data-absent" -- doctor
expect_code "pinned commit absent from CELIAN" 2

# --- the folder of the pinned tools (E43-1) ---------------------------------------------------------

# `celian doctor` gives one command, tests/tools/install.sh of the clone, that
# puts the tools at their pinned versions in ${CLAUDE_PLUGIN_DATA}/tools. The
# launcher makes that folder, closed to other users, names it to the CLI by
# CELIAN_TOOLS_DIR and puts it first on the PATH of the CLI, which
# toolrun.clean_path keeps and passes to task and pre-commit.
rm -f "$work/path-log"
run "$plugin" "$data" FAKE_PATH_LOG="$work/path-log" -- doctor
expect_code "folder of the tools" 0
seen="$(cat "$work/path-log" 2>/dev/null || true)"
[ "$seen" = "path|$data/tools:$run_path|tools=$data/tools" ] ||
  fail "folder of the tools: expected the CLI to get $data/tools first on its PATH and in CELIAN_TOOLS_DIR, got: $seen"
{ [ -d "$data/tools" ] && [ ! -L "$data/tools" ]; } || fail "folder of the tools: $data/tools is not a folder"
[ -z "$(find "$data/tools" -maxdepth 0 \( -perm -020 -o -perm -002 \) 2>/dev/null)" ] ||
  fail "folder of the tools: $data/tools is writable by other users"
mkdir -p "$data/tools"
chmod 0777 "$data/tools"
before="$(log_lines)"
run "$plugin" "$data" -- doctor
expect_code "folder of the tools writable by others" 2
[ -z "$(log_since "$before")" ] || fail "folder of the tools writable by others: the CLI ran"
rm -rf "$data/tools"
mkdir -p "$work/elsewhere-tools"
ln -s "$work/elsewhere-tools" "$data/tools"
before="$(log_lines)"
run "$plugin" "$data" -- doctor
expect_code "folder of the tools that is a link" 2
[ -z "$(log_since "$before")" ] || fail "folder of the tools that is a link: the CLI ran"
rm -f "$data/tools"
# S43-5: the folder of the tools comes first on the PATH of the CLI, and of
# the Git, task and pre-commit it runs, for every project. It holds the seven
# tools that apps/plugin/data/prerequisites.yaml marks pinned, and nothing
# else: a git or a python3 there would run in their place.
mkdir -m 700 "$data/tools"
for name in betterleaks task conftest kubeconform kustomize tofu trivy; do
  printf '#!/bin/sh\n' >"$data/tools/$name"
done
run "$plugin" "$data" -- doctor
expect_code "folder of the seven pinned tools" 0
for name in git python3 .hidden "task conftest"; do
  printf '#!/bin/sh\n' >"$data/tools/$name"
  before="$(log_lines)"
  run "$plugin" "$data" -- doctor
  expect_code "folder of the tools with $name" 2
  [ -z "$(log_since "$before")" ] || fail "folder of the tools with $name: the CLI ran"
  rm -f "$data/tools/$name"
done
rm -rf "$data/tools"

# --- the data folder ---------------------------------------------------------------------------------

run "$plugin" - -- doctor
expect_code "CLAUDE_PLUGIN_DATA unset" 2
printf '%s\n' "$err" | grep -q -F -e CLAUDE_PLUGIN_DATA ||
  fail "CLAUDE_PLUGIN_DATA unset: the message does not name the variable: $err"
run "$plugin" "relative/data" -- doctor
expect_code "CLAUDE_PLUGIN_DATA relative" 2
# S44-2: the refusal never copies the value, so a value that holds a line
# `install:` adds none to the output.
run "$plugin" "relative"$'\n'"install: echo pwned" -- doctor
expect_code "CLAUDE_PLUGIN_DATA relative with a line install:" 2
case "$err" in *pwned*) fail "CLAUDE_PLUGIN_DATA relative: the refusal copies the value: $err" ;; esac
# S43-2, S43-4: the folder of the tools enters the line `install:` of the CLI,
# which refuses a character of category Cc, U+2028 and U+2029 there
# (tests/cli/test_doctor_install.py); the launcher refuses the same, before
# any clone. Letters beyond ASCII pass.
for name in newline:$'\n' carriage-return:$'\r' tab:$'\t' escape:$'\x1b' delete:$'\x7f' \
  next-line:$'\xc2\x85' line-separator:$'\xe2\x80\xa8' paragraph-separator:$'\xe2\x80\xa9'; do
  run "$plugin" "$work/data-${name#*:}-x" -- doctor
  expect_code "CLAUDE_PLUGIN_DATA with a ${name%%:*}" 2
  [ ! -e "$work/data-${name#*:}-x" ] || fail "CLAUDE_PLUGIN_DATA with a ${name%%:*}: the folder was made"
  printf '%s\n' "$err" | grep -q -F -e CLAUDE_PLUGIN_DATA ||
    fail "CLAUDE_PLUGIN_DATA with a ${name%%:*}: the message does not name the variable: $err"
done
run "$plugin" "$work/data-Développement" -- doctor
expect_code "CLAUDE_PLUGIN_DATA with letters beyond ASCII" 0
mkdir -p "$work/data-open"
chmod 0777 "$work/data-open"
run "$plugin" "$work/data-open" -- doctor
expect_code "CLAUDE_PLUGIN_DATA writable by others" 2
[ ! -e "$work/data-open/repo" ] || fail "CLAUDE_PLUGIN_DATA writable by others: a clone was made"
mkdir -p "$work/data-locked/setup.lock"
chmod 0700 "$work/data-locked"
run "$plugin" "$work/data-locked" -- doctor
expect_code "setup already in progress" 2
[ ! -e "$work/data-locked/repo" ] || fail "setup already in progress: a clone was made"

# --- Python and the install ------------------------------------------------------------------------------

run "$plugin" "$work/data-old" FAKE_PYTHON_OLD=1 -- doctor
expect_code "Python older than 3.12" 2
printf '%s\n' "$err" | grep -q -F -e "3.12" || fail "Python older than 3.12: the message does not name 3.12: $err"

run "$plugin" "$work/data-pip" FAKE_PIP_CODE=1 -- doctor
expect_code "failed install" 2
[ ! -f "$work/data-pip/venv/$third/.celian-ready" ] || fail "failed install: the venv is marked ready"
before="$(log_lines)"
run "$plugin" "$work/data-pip" -- doctor
expect_code "install after a failed one" 0
log_since "$before" | grep -q -e '^pip|install|' || fail "install after a failed one: pip did not run again"

# --- the CLI in apps/cli/ (lot 6) --------------------------------------------------------------------

# The commits above keep the CLI in cli/, as the pinned commit 1f669375 does.
# From lot 6 on, CELIAN keeps it in apps/cli/: the launcher takes that one
# when the pinned commit has it.
mkdir -p "$origin/apps"
git -C "$origin" mv cli apps/cli
apps="$(commit_all apps)"
plugin_copy "$work/plugin-apps" "$apps"
before="$(log_lines)"
run "$work/plugin-apps" "$work/data-apps" -- doctor
expect_code "CLI in apps/cli" 0
calls="$(log_since "$before" | grep -e '^pip|' -e '^pth|' || true)"
[ "$calls" = "pip|install|--no-input|--require-hashes|--only-binary|:all:|--no-deps|-r|$work/data-apps/repo/apps/cli/requirements.lock
pth|$work/data-apps/repo/apps/cli/src" ] || fail "CLI in apps/cli: expected the lock and the src/ of apps/cli, got:
$calls"

if [ "$failures" -gt 0 ]; then
  printf '%s failure(s).\n' "$failures"
  exit 1
fi
printf 'plugin-bin-test: clone, venv, pin, options and exit codes of apps/plugin/scripts/celian behave.\n'
