#!/usr/bin/env bash
# Tests of scripts/ci/plugin-trial.sh, the plugin trial of the blueprint matrix
# (spec 004, T019; FR-018, SC-001, SC-002, SC-005, SC-007), with no network, no
# Python and no tool of the checks. CELIAN_PYTHON names a stand-in for the CLI
# (tests/ci/fakes/trial/python) that acts out contracts/cli-plugin.md and
# prints its JSON as json.dumps(indent=2) does. The trial must:
# - run the CLI with -B, as the launcher of the plugin does (S37-5);
# - play doctor, the interview, the spec, generate, adr-write, the text of the
#   ADR, adr-check, check and commit, in that order, and pass when each keeps
#   to the contract; write durations.tsv and durations.md, one row per step,
#   one per step that generate prints, one per check of the report;
# - answer each question with the default of the CLI, but for the targets and
#   the profile of the combination, a list default joined by commas;
# - write a choice by --set, and a text or a list as the skill does since
#   S39-2 and S40-1: at the path of the field answer_file of the last
#   --pending, as the Write tool writes it, once that path is the file named
#   after the delimiter in .celian-answer-files beside the answers file, then
#   passed by --set-file <id> --delimiter <delimiter>, with no path; never by
#   --set-stdin or a here-document. The stand-in refuses --set for a text or
#   a list, --set-stdin, a path given to --set-file, a wrong delimiter, a file
#   out of that folder at mode 0700, removes the file once read, and logs
#   what it read; the trial makes no folder of answers of its own;
# - fail at the step of the answer when answer_file is not beside the answers
#   file;
# - write the fixed text between the marked lines of the ADR, and nothing else;
# - fail, naming the step, and keep durations.md, when a step fails: doctor,
#   generate, check; when more than twelve questions are asked (SC-001), when
#   adr-write writes another count of ADR than the targets ask (SC-005), when
#   check runs up on a render without local/ or skips it on one with local/,
#   when the report of check holds no check,
#   when a default would need unescaping, when a default holds the delimiter,
#   when a file that the .gitignore of CELIAN hides appears in the checkout
#   (S37-5);
# - refuse a wrong call: an unknown combination, a work folder not empty.
#
# Usage: bash tests/ci/plugin-trial-test.sh
set -euo pipefail

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(CDPATH='' cd -- "$here/../.." && pwd)"
script="$root/scripts/ci/plugin-trial.sh"
fake="$here/fakes/trial/python"

failures=0
fail() {
  failures=$((failures + 1))
  printf 'FAIL: %s\n' "$1"
}

scratch="$(mktemp -d)"
# S37-5: an ignored file that a case writes in the checkout, removed on exit.
probe="$root/apps/cli/src/celian/__pycache__/plugin-trial-test-$$.pyc"
cleanup() {
  rm -rf "$scratch"
  rm -f "$probe"
  rmdir "$(dirname -- "$probe")" 2>/dev/null || true
}
trap cleanup EXIT
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_NAME=trial-test GIT_AUTHOR_EMAIL=trial-test@example.invalid
export GIT_COMMITTER_NAME=trial-test GIT_COMMITTER_EMAIL=trial-test@example.invalid
export CELIAN_PYTHON="$fake"

case_number=0
work=""
out=""
status=0
# trial COMBINATION [VAR=VALUE...]: run the trial into a new work folder, with
# the stand-in set by the variables; sets work, out and status.
trial() {
  local combination="$1"
  shift
  case_number=$((case_number + 1))
  work="$scratch/case-$case_number"
  status=0
  out="$(env FAKE_LOG="$scratch/case-$case_number.log" "$@" bash "$script" "$combination" "$work" 2>&1)" || status=$?
}

# has_row STEP: durations.tsv of the last trial has a row for STEP.
has_row() {
  awk -F '\t' -v step="$1" '$1 == step { found = 1 } END { exit !found }' "$work/durations.tsv"
}

expect_failure() {
  local name="$1" step="$2"
  [ "$status" -eq 1 ] || fail "$name: exit $status, expected 1. Output: $out"
  grep -q -F -e "plugin-trial: FAIL: $step:" <<<"$out" || fail "$name: the failure does not name the step $step. Output: $out"
  grep -q -F -e "failed at $step" "$work/durations.md" 2>/dev/null ||
    fail "$name: durations.md does not say the trial failed at $step"
}

if [ ! -f "$script" ]; then
  fail "scripts/ci/plugin-trial.sh is missing"
  printf '%s failure(s).\n' "$failures"
  exit 1
fi

# --- a render for GCP alone ---------------------------------------------------------

trial gcp-only
[ "$status" -eq 0 ] || fail "gcp-only: exit $status, expected 0. Output: $out"
for step in doctor interview spec generate "generate: render" "generate: git-init" adr-write adr-text \
  adr-check check "check: adr-check" "check: hooks-agent" "check: hooks" "check: static" "check: test" commit total; do
  has_row "$step" || fail "gcp-only: durations.tsv has no row $step"
done
! has_row "check: up" || fail "gcp-only: a row check: up, though the render has no local/"
order="$(awk -F '\t' 'NR > 1 && $1 !~ /: / { printf "%s ", $1 }' "$work/durations.tsv")"
[ "$order" = "doctor interview spec generate adr-write adr-text adr-check check commit total " ] ||
  fail "gcp-only: the steps run in the order '$order'"
grep -q -E -e '^interview	[0-9]+	0	4 question\(s\): targets project-name owners region$' "$work/durations.tsv" ||
  fail "gcp-only: the interview row does not count the four questions of GCP alone: $(grep '^interview' "$work/durations.tsv")"
grep -q -x -F -e 'targets=gcp' "$work/gcp-only/celian-answers.yaml" ||
  fail "gcp-only: the targets answer is not gcp"
grep -q -x -F -e 'project-name=gcp-only' "$work/gcp-only/celian-answers.yaml" ||
  fail "gcp-only: the project name is not the default, the folder of the session"
grep -q -x -F -e 'owners=@celian-trial' "$work/gcp-only/celian-answers.yaml" ||
  fail "gcp-only: the list default of owners is not taken"
grep -q -E -e '^check: hooks	1\.25		pass, from the report$' "$work/durations.tsv" ||
  fail "gcp-only: the row check: hooks does not carry the duration of the report"
grep -q -F -e '### Plugin trial, gcp-only: passed' "$work/durations.md" ||
  fail "gcp-only: durations.md does not say the trial passed"
grep -q -F -e '| commit |' "$work/durations.md" || fail "gcp-only: durations.md has no row commit"
adr="$work/project/docs/adr/ADR-001-fake.md"
if [ -f "$adr" ]; then
  expected="$(printf '%s\n' '<!-- celian:agent context -->' '' \
    "Texte fixe de l'essai du plugin, à la place du contexte de l'agent." '' '<!-- celian:agent end -->')"
  grep -q -F -e "$expected" <<<"$(cat "$adr")" ||
    fail "gcp-only: the context of the ADR is not the fixed text between its marked lines"
  [ "$(wc -l <"$adr" | tr -d ' ')" -eq 22 ] ||
    fail "gcp-only: the ADR has $(wc -l <"$adr" | tr -d ' ') lines, 22 expected: 18 of the render and 4 for the two texts"
else
  fail "gcp-only: no ADR in the project"
fi
[ "$(git -C "$work/project" rev-list --count HEAD 2>/dev/null)" = 1 ] || fail "gcp-only: the project has no first commit"
# S37-12, S39-2, S40-1: the path of the skill, a choice by --set, a text or a
# list in the file that --pending names, beside the answers file.
log="$scratch/case-$case_number.log"
grep -q -E -e '^python -B -m celian answers [^ ]+ --set=targets=gcp --pending --github-account celian-trial$' "$log" ||
  fail "gcp-only: the choice targets is not written by --set"
for id in project-name owners region; do
  grep -q -E -e "^python -B -m celian answers [^ ]+ --set-file $id --delimiter CELIAN_ANSWER_[0-9a-f]{32} --pending --github-account celian-trial\$" "$log" ||
    fail "gcp-only: $id is not written by --set-file <id> with the delimiter of --pending, and no path (S40-1)"
  ! grep -q -F -e "--set=$id=" "$log" || fail "gcp-only: $id is written by --set, on the command line (S37-12)"
done
! grep -q -F -e "--set-stdin" "$log" || fail "gcp-only: an answer goes by --set-stdin, through the shell (S39-2)"
for line in "file project-name=gcp-only" "file owners=@celian-trial" "file region=europe-west9"; do
  grep -q -x -F -e "$line" "$log" || fail "gcp-only: the stand-in did not read \"${line#file }\" in the file of the answer"
done
folder="$work/gcp-only/.celian-answer-files"
[ "$(find "$folder" -maxdepth 0 -perm 700 2>/dev/null)" = "$folder" ] ||
  fail "gcp-only: no folder $folder at mode 0700 beside the answers file (S40-1)"
[ -z "$(find "$folder" -type f 2>/dev/null)" ] || fail "gcp-only: a file of an answer stayed in $folder (S39-2)"
[ ! -e "$work/plugin-data" ] || fail "gcp-only: the trial made $work/plugin-data, a folder of answers of its own (S40-1)"

# --- a render with the local target ---------------------------------------------------

trial local-lite
[ "$status" -eq 0 ] || fail "local-lite: exit $status, expected 0. Output: $out"
has_row "check: up" || fail "local-lite: no row check: up, though the render has local/"
grep -q -x -F -e 'profile=lite' "$work/local-lite/celian-answers.yaml" 2>/dev/null ||
  fail "local-lite: the profile answer is not lite"
grep -q -x -F -e 'targets=local' "$work/local-lite/celian-answers.yaml" 2>/dev/null ||
  fail "local-lite: the targets answer is not local"

trial both-standard
[ "$status" -eq 0 ] || fail "both-standard: exit $status, expected 0. Output: $out"
grep -q -x -F -e 'targets=local-and-gcp' "$work/both-standard/celian-answers.yaml" 2>/dev/null ||
  fail "both-standard: the targets answer is not local-and-gcp"
grep -q -E -e '^adr-write	[0-9]+	0	6 ADR$' "$work/durations.tsv" ||
  fail "both-standard: adr-write does not write the six ADR of two targets"

# --- failures ---------------------------------------------------------------------------

trial gcp-only FAKE_DOCTOR_CODE=2
expect_failure "doctor exits 2" doctor
! has_row interview || fail "doctor exits 2: the interview ran all the same"

trial gcp-only FAKE_GENERATE_CODE=2
expect_failure "generate exits 2" generate

trial gcp-only FAKE_CHECK_CODE=3
expect_failure "check exits 3" check
has_row "check: hooks" || fail "check exits 3: the checks of the report are not in durations.tsv"
! has_row commit || fail "check exits 3: commit ran all the same"
grep -q -F -e 'check exits 3, status human, reason blueprint, attempt 0' <<<"$out" || fail "check exits 3: the status and the reason of the report are not named"

trial gcp-only FAKE_EXTRA_QUESTIONS=9
expect_failure "thirteen questions" interview
grep -q -F -e "13 questions, more than the 12 of SC-001" <<<"$out" || fail "thirteen questions: the cap of SC-001 is not named. Output: $out"

trial gcp-only FAKE_ADR_COUNT=1
expect_failure "one ADR for GCP alone" adr-write

trial gcp-only FAKE_CHECK_UP=1
expect_failure "up on a render without local/" check

trial gcp-only FAKE_CHECK_NONE=1
expect_failure "a report without checks" check

trial gcp-only FAKE_ESCAPED=1
expect_failure "a default to unescape" interview-1

trial gcp-only FAKE_DELIMITER_IN_DEFAULT=1
expect_failure "a default that holds the delimiter" interview-2
grep -q -F -e "holds the delimiter" <<<"$out" || fail "a default that holds the delimiter: the reason is not named. Output: $out"

trial gcp-only FAKE_ANSWER_FILE_ELSEWHERE=1
expect_failure "an answer_file out of the folder beside the answers file" interview-2
grep -q -F -e "answer_file" <<<"$out" || fail "an answer_file elsewhere: the field is not named. Output: $out"
[ -z "$(find "$work/gcp-only" -maxdepth 1 -name 'CELIAN_ANSWER_*' 2>/dev/null)" ] ||
  fail "an answer_file elsewhere: the trial wrote the answer there"

trial gcp-only FAKE_IGNORED_FILE="$probe"
expect_failure "an ignored file written in the checkout" checkout
grep -q -F -e "${probe#"$root/"}" <<<"$out" || fail "an ignored file written in the checkout: the file is not named. Output: $out"
rm -f "$probe"

# --- wrong calls ---------------------------------------------------------------------------

status=0
out="$(bash "$script" aws-only "$scratch/wrong" 2>&1)" || status=$?
[ "$status" -eq 2 ] || fail "an unknown combination: exit $status, expected 2"
[ ! -e "$scratch/wrong" ] || fail "an unknown combination: the work folder was created"

mkdir "$scratch/full"
echo "kept" >"$scratch/full/file"
status=0
out="$(env FAKE_LOG="$scratch/full.log" bash "$script" gcp-only "$scratch/full" 2>&1)" || status=$?
[ "$status" -eq 2 ] || fail "a work folder not empty: exit $status, expected 2"
[ "$(cat "$scratch/full/file")" = kept ] || fail "a work folder not empty: its file was changed"

status=0
out="$(bash "$script" gcp-only 2>&1)" || status=$?
[ "$status" -eq 2 ] || fail "one argument: exit $status, expected 2"

if [ "$failures" -gt 0 ]; then
  printf '%s failure(s).\n' "$failures"
  exit 1
fi
printf 'plugin-trial-test: all cases pass.\n'
