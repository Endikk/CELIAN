#!/usr/bin/env bash
# The plugin trial (spec 004, T019; FR-018, SC-001, SC-002, SC-005 to SC-007;
# research RS-10): the path that the skills start, check and deliver of
# apps/plugin/skills/ drive, played by the celian CLI alone, without Claude Code and
# without the model, on one combination of targets and profile, each step
# timed. The job matrix-trial (<combination>) of
# .github/workflows/blueprint-matrix.yml runs it on each combination.
#
# The steps, in the order of the skills:
# - doctor: every tool of apps/plugin/data/prerequisites.yaml is on the PATH;
# - interview: `answers --pending`, then an answer to the first question of
#   the list, until the list is empty, as the skill start asks them. A choice
#   goes by `answers --set=<id>=<value> --pending`. A text or a list is
#   written at the path of the field `answer_file` that the last `--pending`
#   printed, once that path is the file named after the delimiter in the
#   folder .celian-answer-files beside the answers file, which the CLI makes
#   at mode 0700 (S40-1), then passed by
#   `answers --set-file <id> --delimiter <delimiter> --pending`, as the skill
#   writes it with the Write tool (S37-1, S37-9, S39-2): the answer never
#   enters a command line nor a shell, and the command names no file. Each
#   answer is the default that the CLI offers, but for the targets and the
#   profile, which choose the combination. At most twelve questions (SC-001);
# - spec: `answers --out`, a spec written and valid;
# - generate, then adr-write: 2, 5 or 6 ADR as the targets ask (SC-005);
# - adr-text: a fixed text between the marked lines of each ADR, where the
#   agent writes the context and the consequences, and nothing else;
# - adr-check;
# - check: `check --json`, its hooks, task -x check, task -x test, and
#   task -x up when the render has local/; one more row per check, with the
#   duration that the report gives;
# - commit: the first commit, with the hooks of the project;
# - checkout: no file that the .gitignore of CELIAN hides appeared in the
#   checkout during the trial. The CLI runs with -B, as the launcher of the
#   plugin runs it, and that launcher refuses a clone holding such a file
#   (S37-5).
# The trial stops there. Creating the GitHub repository and pushing belong to
# the skill deliver, after the confirmation of the tech lead: nothing leaves
# the machine, and no cloud command runs. The GitHub account is a name given
# to --github-account, as the skill gives the one gh read; gh is never run.
# Each CLI call starts from the folder of the answers file, as the skill runs
# from the folder of the session; the name of that folder is the combination,
# and the default name of the project.
#
# The CLI prints its JSON with json.dumps(indent=2) (cli.py, answers.py): one
# key per line, a nested key indented two more spaces, every line break
# structural. The trial reads `--pending` and the report of `check` that way,
# with awk, and refuses a value it would have to unescape. An answer goes to
# the CLI in a file, never through the shell (S39-2): only the id and the
# delimiter, held to the pattern the CLI draws, enter its command (S40-1).
#
# Usage: scripts/ci/plugin-trial.sh <combination> <work folder>
# combination: local-lite, local-standard, both-lite, both-standard or
# gcp-only (tests/matrix/test_matrix_combinations.py). The work folder must
# not exist, or be empty. The trial writes there the answers, the folder of
# the answer files that the CLI makes beside them, and the spec
# (<combination>/), the project (project/), the output of each step (logs/),
# durations.tsv and durations.md, a table for the summary of a job; the last
# two hold the steps done so far when a step fails.
# Environment: CELIAN_PYTHON, the interpreter that holds the lock of
# apps/cli/requirements.lock (python by default); on the PATH, the tools of
# apps/plugin/data/prerequisites.yaml; a Git identity for the first commit, in the
# global Git configuration: celian commit gives Git no GIT_* variable (RS-07).
# A render with local/ keeps its cluster after the trial, as the tech lead
# gets it; `task down` in the project stops it.
# Exits 0 when every step passes, 1 when a step fails (named, with the end of
# its output), 2 on a wrong call.
set -euo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
readonly ACCOUNT="celian-trial"
readonly MAX_QUESTIONS=12
# A guard against a list of questions that never empties.
readonly MAX_ROUNDS=30
readonly CONTEXT_TEXT="Texte fixe de l'essai du plugin, à la place du contexte de l'agent."
readonly CONSEQUENCES_TEXT="Texte fixe de l'essai du plugin, à la place des conséquences de l'agent."
readonly TAIL_LINES=40
# The delimiter that `celian answers --pending` draws (answers.py, S37-9).
readonly DELIMITER_RE='^CELIAN_ANSWER_[0-9a-f]{32}$'
# The folder of the answer files, that the CLI makes beside the answers file
# (answer_file.py, S40-1).
readonly ANSWER_FOLDER_NAME=".celian-answer-files"

die() {
  printf 'plugin-trial: %s\n' "$1" >&2
  exit 2
}

[ "$#" -eq 2 ] || die "usage: scripts/ci/plugin-trial.sh <combination> <work folder>"
combination="$1"
work="$2"
case "$combination" in
  local-lite) targets=local profile=lite adr_count=2 ;;
  local-standard) targets=local profile=standard adr_count=2 ;;
  both-lite) targets=local-and-gcp profile=lite adr_count=6 ;;
  both-standard) targets=local-and-gcp profile=standard adr_count=6 ;;
  gcp-only) targets=gcp profile="" adr_count=5 ;;
  *) die "'$combination' is not a combination: local-lite, local-standard, both-lite, both-standard or gcp-only." ;;
esac

python="${CELIAN_PYTHON:-python}"
command -v "$python" >/dev/null 2>&1 || die "$python is not on PATH: set CELIAN_PYTHON."
if [ -e "$work" ] && [ -n "$(ls -A "$work")" ]; then
  die "$work is not empty: give a new folder."
fi
mkdir -p "$work"
work="$(CDPATH='' cd -- "$work" && pwd)"
session="$work/$combination"
logs="$work/logs"
project="$work/project"
answers="$session/celian-answers.yaml"
spec="$session/celian-spec.yaml"
tsv="$work/durations.tsv"
markdown="$work/durations.md"
mkdir "$session" "$logs"
# The folder of the file of each free answer, as the CLI names it beside the
# answers file, whose path the trial gives absolute.
answer_folder="$session/$ANSWER_FOLDER_NAME"
printf 'step\tseconds\tcode\tnote\n' >"$tsv"

started_at="$(date +%s)"
result="failed"
failed_step=""

# row STEP SECONDS CODE NOTE: one line of durations.tsv.
row() {
  printf '%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$4" >>"$tsv"
}

# write_markdown: durations.md from durations.tsv, with the total so far.
write_markdown() {
  local total=$(($(date +%s) - started_at)) shown="$result"
  [ -z "$failed_step" ] || shown="$result at $failed_step"
  {
    printf '### Plugin trial, %s: %s\n\n' "$combination" "$shown"
    printf '| Step | Seconds | Code | Note |\n| --- | --- | --- | --- |\n'
    awk -F '\t' 'NR > 1 { printf "| %s | %s | %s | %s |\n", $1, $2, $3, $4 }' "$tsv"
    printf '\nTotal: %s s, interview answered at once, with no time to think. ' "$total"
    printf 'The criterion of the MVP is 15 minutes, 900 s (SC-007): compared, not judged here.\n'
  } >"$markdown"
}
trap write_markdown EXIT

# fail STEP MESSAGE: name the step that failed, show the end of its output,
# then stop with 1.
fail() {
  failed_step="$1"
  printf 'plugin-trial: FAIL: %s: %s\n' "$1" "$2" >&2
  local file
  for file in "$logs/$1.out" "$logs/$1.err"; do
    if [ -s "$file" ]; then
      printf -- '--- end of %s\n' "${file#"$work"/}" >&2
      tail -n "$TAIL_LINES" "$file" >&2
    fi
  done
  exit 1
}

# celian ARG...: the CLI of this checkout, from the folder of the session.
celian() {
  (CDPATH='' cd -- "$session" && PYTHONPATH="$root/apps/cli/src" "$python" -B -m celian "$@")
}

# timed STEP ARG...: run the CLI, its output in logs/STEP.out and .err; sets
# step_code and step_seconds.
step_code=0
step_seconds=0
timed() {
  local name="$1" begin
  shift
  begin="$(date +%s)"
  step_code=0
  celian "$@" >"$logs/$name.out" 2>"$logs/$name.err" || step_code=$?
  step_seconds=$(($(date +%s) - begin))
}

# file_step STEP DELIMITER FILE ANSWER ID ARG...: ANSWER written in FILE, the
# answer_file of the last --pending, as the skill start writes it with the
# Write tool, once FILE is the file named DELIMITER in the folder of the
# answer files beside the answers file; then `answers <answers file>
# --set-file ID --delimiter DELIMITER ARG...`; sets step_code and
# step_seconds like timed. The CLI removes the file once read.
file_step() {
  local name="$1" delimiter="$2" file="$3" answer="$4" id="$5"
  shift 5
  [[ "$delimiter" =~ $DELIMITER_RE ]] || fail "$name" "the delimiter of --pending is not one the CLI draws: '$delimiter'"
  [ "$file" = "$answer_folder/$delimiter" ] ||
    fail "$name" "the answer_file of --pending is '$file', not the file named after the delimiter in $answer_folder (S40-1)"
  case "$answer" in
    *"$delimiter"* | *$'\n'* | *$'\r'*)
      fail "$name" "the answer holds the delimiter or a line break: the skill asks again, the trial stops"
      ;;
  esac
  if [ -e "$file" ] || [ -L "$file" ]; then
    fail "$name" "a file is already named after the delimiter of --pending: each answer has a new one"
  fi
  printf '%s' "$answer" >"$file"
  timed "$name" answers "$answers" --set-file "$id" --delimiter "$delimiter" "$@"
  if [ "$step_code" -eq 0 ] && { [ -e "$file" ] || [ -L "$file" ]; }; then
    fail "$name" "the CLI kept the file of the answer: it removes it once read (S39-2)"
  fi
}

# json_delimiter FILE: the delimiter of the object that `answers --pending`
# prints.
json_delimiter() {
  json_text "$1" delimiter
}

# json_text FILE KEY: a text of the top level of the object that
# `answers --pending` prints, such as answer_file (S40-1); "unescape" when the
# text holds a backslash, which the trial would have to unescape.
json_text() {
  awk -v key="$2" '
    index($0, "  \"" key "\": \"") == 1 {
      line = $0; sub(/^  "[a-z_]+": "/, "", line); sub(/",?$/, "", line)
      if (line ~ /\\/) { print "unescape" } else { print line }
      exit
    }
  ' "$1"
}

# json_first_question FILE: "<id>\t<kind>\t<value>" of the first question of
# the list "questions" that `answers --pending` prints, a list default joined
# by commas, a null default empty. Nothing for an empty list.
json_first_question() {
  awk '
    function value(line) { sub(/^[^:]*: /, "", line); sub(/,$/, "", line); return line }
    function plain(text) { if (text ~ /\\/) bad = 1; gsub(/^"|"$/, "", text); return text }
    /^  "questions": \[/ { inside = 1; next }
    !inside { next }
    /^  "/ || /^    }/ { exit }
    /^      "id": / { id = plain(value($0)) }
    /^      "kind": / { kind = plain(value($0)) }
    /^      "default": \[$/ { in_list = 1; next }
    in_list && /^      \]/ { in_list = 0; next }
    in_list { item = $0; sub(/^ +/, "", item); sub(/,$/, "", item); joined = joined (joined == "" ? "" : ",") plain(item); next }
    /^      "default": / { text = value($0); joined = (text == "null") ? "" : plain(text) }
    END {
      if (bad) { print "unescape"; exit }
      if (id != "") printf "%s\t%s\t%s\n", id, kind, joined
    }
  ' "$1"
}

# json_checks FILE: "<name>\t<status>\t<duration_s>" per check of the report
# of `check --json`, in its order.
json_checks() {
  awk '
    function value(line) { sub(/^[^:]*: /, "", line); sub(/,$/, "", line); gsub(/^"|"$/, "", line); return line }
    /^    \{/ { name = ""; status = ""; seconds = "" }
    /^      "name": / { name = value($0) }
    /^      "status": / { status = value($0) }
    /^      "duration_s": / { seconds = value($0) }
    /^    \}/ { if (name != "") printf "%s\t%s\t%s\n", name, status, seconds }
  ' "$1"
}

# json_top FILE KEY: a key of the top level of the report, unquoted.
json_top() {
  awk -v key="$2" '
    index($0, "  \"" key "\": ") == 1 { line = $0; sub(/^[^:]*: /, "", line); sub(/,$/, "", line); gsub(/^"|"$/, "", line); print line; exit }
  ' "$1"
}

# ignored_files: each file of the checkout that its .gitignore hides ("!!").
# "traditional: Show ignored files and directories, unless
# --untracked-files=all is specified, in which case individual files in
# ignored directories are displayed" (<https://git-scm.com/docs/git-status>,
# Git 2.53.0 to 2.56.1, read on 2026-12-07): a file added to a __pycache__/
# that was already there shows too, where --ignored=matching would show the
# folder alone, before and after.
ignored_files() {
  git -C "$root" status --porcelain --untracked-files=all --ignored=traditional | sed -n 's/^!! //p'
}
ignored_before="$(ignored_files)"

# --- doctor ------------------------------------------------------------------------

timed doctor doctor
missing="$(grep -c -E -e '^missing: ' "$logs/doctor.out" || true)"
row doctor "$step_seconds" "$step_code" "$missing tool(s) missing"
[ "$step_code" -eq 0 ] || fail doctor "celian doctor exits $step_code, the skill start stops here"

# --- interview ---------------------------------------------------------------------

begin="$(date +%s)"
questions=0
asked=""
timed interview-0 answers "$answers" --pending --github-account "$ACCOUNT"
[ "$step_code" -eq 0 ] || fail interview-0 "answers --pending exits $step_code"
pending="$logs/interview-0.out"
while :; do
  first="$(json_first_question "$pending")"
  [ -n "$first" ] || break
  [ "$first" != unescape ] || fail "interview-$questions" "a question carries a value the trial would have to unescape"
  questions=$((questions + 1))
  [ "$questions" -le "$MAX_ROUNDS" ] || fail "interview-$((questions - 1))" "the list of questions does not empty"
  IFS=$'\t' read -r id kind answer <<<"$first"
  case "$id" in
    targets) answer="$targets" ;;
    profile) answer="$profile" ;;
  esac
  [ -n "$answer" ] || fail "interview-$((questions - 1))" "the question $id has no default and the trial no answer"
  asked="$asked $id"
  case "$kind" in
    choice)
      timed "interview-$questions" answers "$answers" "--set=$id=$answer" --pending --github-account "$ACCOUNT"
      [ "$step_code" -eq 0 ] || fail "interview-$questions" "answers --set=$id=... exits $step_code"
      ;;
    text | list)
      delimiter="$(json_delimiter "$pending")"
      file_step "interview-$questions" "$delimiter" "$(json_text "$pending" answer_file)" "$answer" "$id" \
        --pending --github-account "$ACCOUNT"
      [ "$step_code" -eq 0 ] || fail "interview-$questions" "answers --set-file $id exits $step_code"
      ;;
    *) fail "interview-$((questions - 1))" "the question $id has the kind '$kind', neither choice, text nor list" ;;
  esac
  pending="$logs/interview-$questions.out"
done
row interview "$(($(date +%s) - begin))" 0 "$questions question(s):$asked"
[ "$questions" -le "$MAX_QUESTIONS" ] ||
  fail interview "$questions questions, more than the $MAX_QUESTIONS of SC-001"
[ "$questions" -gt 0 ] || fail interview "no question asked"

# --- spec --------------------------------------------------------------------------

timed spec answers "$answers" --out "$spec" --github-account "$ACCOUNT"
row spec "$step_seconds" "$step_code" ""
[ "$step_code" -eq 0 ] || fail spec "answers --out exits $step_code"

# --- generate ----------------------------------------------------------------------

timed generate generate "$spec" "$project"
row generate "$step_seconds" "$step_code" ""
[ "$step_code" -eq 0 ] || fail generate "generate exits $step_code"
# The steps that generate times itself (FR-019 of spec 002): "step <name>: <n> s".
while IFS=$'\t' read -r name seconds; do
  row "generate: $name" "$seconds" "" "printed by generate"
done < <(sed -n -E 's/^step ([a-z0-9 _-]+): ([0-9.]+) s$/\1\t\2/p' "$logs/generate.out")
if [ -d "$project/local" ]; then has_local=yes; else has_local=no; fi
case "$targets" in
  gcp) [ "$has_local" = no ] || fail generate "a render for GCP alone has local/" ;;
  *) [ "$has_local" = yes ] || fail generate "a render with the local target has no local/" ;;
esac

# --- ADR ---------------------------------------------------------------------------

timed adr-write adr-write "$project"
written="$(grep -c -E -e '^wrote: docs/adr/' "$logs/adr-write.out" || true)"
row adr-write "$step_seconds" "$step_code" "$written ADR"
[ "$step_code" -eq 0 ] || fail adr-write "adr-write exits $step_code"
[ "$written" -eq "$adr_count" ] || fail adr-write "$written ADR written, $adr_count expected for $combination"

# The text of the agent: between the marked lines, nothing else.
begin="$(date +%s)"
filled=0
for adr in "$project"/docs/adr/*.md; do
  [ -f "$adr" ] || continue
  grep -q -x -F -e '<!-- celian:agent context -->' "$adr" || continue
  awk -v context="$CONTEXT_TEXT" -v consequences="$CONSEQUENCES_TEXT" '
    skipping && $0 == "<!-- celian:agent end -->" { print ""; print text; print ""; print; skipping = 0; next }
    skipping { next }
    $0 == "<!-- celian:agent context -->" { print; text = context; skipping = 1; next }
    $0 == "<!-- celian:agent consequences -->" { print; text = consequences; skipping = 1; next }
    { print }
  ' "$adr" >"$work/adr.tmp"
  cat "$work/adr.tmp" >"$adr"
  filled=$((filled + 1))
done
rm -f "$work/adr.tmp"
row adr-text "$(($(date +%s) - begin))" 0 "$filled ADR filled with a fixed text"
[ "$filled" -eq "$adr_count" ] || fail adr-text "$filled ADR filled, $adr_count expected"

timed adr-check adr-check "$project"
row adr-check "$step_seconds" "$step_code" ""
[ "$step_code" -eq 0 ] || fail adr-check "adr-check exits $step_code"

# --- check -------------------------------------------------------------------------

timed check check "$project" --json
report="$logs/check.out"
verdict="status $(json_top "$report" status), reason $(json_top "$report" reason), attempt $(json_top "$report" attempt)"
row check "$step_seconds" "$step_code" "$verdict"
while IFS=$'\t' read -r name status seconds; do
  row "check: $name" "$seconds" "" "$status, from the report"
done < <(json_checks "$report")
[ "$step_code" -eq 0 ] || fail check "check exits $step_code, $verdict"
ran="$(json_checks "$report" | awk -F '\t' '{ printf "%s ", $1 }')"
[ -n "$ran" ] || fail check "no check read from the report of check --json"
case "$has_local:$ran" in
  yes:*" up "*) ;;
  yes:*) fail check "the render has local/, and check did not run up: $ran" ;;
  no:*" up "*) fail check "the render has no local/, and check ran up: $ran" ;;
esac

# --- commit ------------------------------------------------------------------------

timed commit commit "$project"
committed="$(sed -n -E 's/^committed: ([0-9a-f]{40}) .*$/\1/p' "$logs/commit.out")"
row commit "$step_seconds" "$step_code" "${committed:-no commit}"
[ "$step_code" -eq 0 ] || fail commit "commit exits $step_code"
[ -n "$committed" ] || fail commit "no line committed: <sha> <message>"
[ "$(git -C "$project" rev-parse HEAD)" = "$committed" ] || fail commit "HEAD of the project is not $committed"
[ "$(git -C "$project" rev-list --count HEAD)" -eq 1 ] || fail commit "the project has more than one commit"
[ -z "$(git -C "$project" status --porcelain)" ] || fail commit "the tree of the project is not clean after the commit"

# --- the checkout of CELIAN ---------------------------------------------------------

# S37-5: the launcher of the plugin refuses a clone that holds a file its
# .gitignore hides, so no pass of the CLI may write one there.
ignored_after="$(ignored_files)"
if [ "$ignored_after" != "$ignored_before" ]; then
  fail checkout "the CLI wrote files that the .gitignore of CELIAN hides in $root, so the launcher of the plugin would refuse its clone:
$(diff <(printf '%s\n' "$ignored_before") <(printf '%s\n' "$ignored_after") | sed -n 's/^> //p')"
fi

result="passed"
row total "$(($(date +%s) - started_at))" 0 "doctor to commit, no time to think"
printf 'plugin-trial: %s: every step passed.\n' "$combination"
cat "$tsv"
