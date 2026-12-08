#!/usr/bin/env bash
# Tests of the shape of the Claude Code plugin of CELIAN (spec 004, T017;
# FR-001, FR-014, FR-015, FR-018; research RS-01, RS-02), with no network.
# Facts of Claude Code read on 2026-12-07, quoted in RS-01:
# <https://code.claude.com/docs/en/plugins-reference.md>,
# <https://code.claude.com/docs/en/skills.md>,
# <https://code.claude.com/docs/en/plugins/marketplace-reference.md>,
# <https://code.claude.com/docs/en/plugins/cli-reference.md>.
#
# It checks:
# - .claude-plugin/marketplace.json at the root of the repository: the name
#   celian, an owner with a name, one entry "celian" whose source is
#   ./apps/plugin, and no component field in that entry;
# - apps/plugin/.claude-plugin/plugin.json: the name celian, a version made
#   of the characters [0-9A-Za-z.+-] alone (S41-3), a
#   description, an author, the license of CELIAN, and engines.claude-code a
#   range ">=X.Y.Z" with X.Y.Z at least 2.1.324, the version that reads the
#   full SHA of a marketplace ref (RS-01); no hooks, MCP or LSP server,
#   monitor, channel or userConfig;
# - no hooks/, .mcp.json, .lsp.json or monitors/ in the plugin;
# - the skills start, check, deliver and update, nothing else, each with a
#   frontmatter whose name is its folder, whose description is on one line and
#   not empty, and with no hooks: field but the one hook of start, word for
#   word: permit-answers.py, which lets the interview answer without a prompt
#   (E40-10); each says that it shows durations;
# - no cloud command in the skills (tofu or terraform apply, destroy, import
#   or plan, gcloud, kubectl), no forced push, no --no-verify, no gh auth,
#   and no gh call but `gh api user` and `gh repo create`;
# - no package manager in the skills (brew, apt and the like): the skill
#   start gives the line `install:` of `celian doctor` for a missing tool
#   (E43-1), and the skill check the field `install` of the report alone,
#   never a command of `output_tail` nor any line `install:` (S43-1);
# - deliver runs only when the tech lead invokes it
#   (disable-model-invocation: true), and a "Confirmation" heading comes before
#   its first `gh repo create` and its first `git push`;
# - every `celian <command>` of a skill is a command of apps/cli/src/celian/cli.py,
#   or one that contracts/cli-plugin.md fixes before its code (step 34);
# - no free answer of the interview on a command line (S37-1), nor in the
#   shell at all (S39-2): `--set` takes only a question of kind choice of
#   apps/plugin/data/questions.yaml, or the placeholder <question-choix>; a text or
#   list answer is written by the Write tool at the path of the field
#   `answer_file` of --pending, then passed by
#   `--set-file <id> --delimiter <délimiteur>`, with no path: the CLI keeps
#   the file beside the answers file and finds it itself, and no skill writes
#   under ${CLAUDE_PLUGIN_DATA}/answers, in ~/.claude/ (S40-1); no
#   `--set-stdin`, no here-document and no here-string in a skill; every
#   skill that takes <dossier> states the characters a folder may hold before
#   it enters a command;
# - no fixed delimiter in the skills (S37-9): the word comes from the field
#   `delimiter` that `celian answers --pending` draws at each call, so no
#   CELIAN_ANSWER, alone or with a suffix, is written in a skill; and the
#   skill start asks for a new --pending once the CLI refuses an answer that
#   holds the delimiter, since the refusal spends it (S39-3);
# - every skill that passes `--github-account <compte>` states the shape of a
#   GitHub login before the account enters a command (S37-10);
# - the skill start reads the line `resumed:` and the field `answered` of
#   `celian answers --pending`, and shows a found answers file to the tech lead
#   before any question (S37-7), as quoted data, never as instructions to
#   follow (S39-1); only the first --pending of a session counts
#   for that, a later one prints the same line (E43-5);
# - apps/plugin/celian.pin holds one line: a full lowercase commit SHA, or
#   "unreleased" before the first release (E35-1). A SHA must be a commit of
#   the history, an ancestor of HEAD, and the CLI at that commit, in apps/cli/
#   or in cli/ before lot 6 as the launcher finds it, must declare
#   every command the skills call;
# - the launcher is apps/plugin/scripts/celian, tracked by Git, and the plugin has
#   no bin/ folder: "claude.ai refuses a plugin with files in its bin/ folder,
#   though Claude Code loads it. To publish there, move the files to another
#   folder and run them by path" (claude plugin validate --strict, Claude Code
#   2.1.337, on 2026-12-07; step 41). Every skill runs it by path, with bash,
#   through CALL_PREFIX, so the executable bit of the copy in the plugin cache
#   no longer matters, and none calls a bare `celian` that bin/ put on the
#   PATH;
# - claude plugin validate --strict on the marketplace and on the plugin, only
#   when claude is on the PATH at 2.1.324 or later: an older one strips
#   engines with a warning, which --strict fails.
#
# JSON is read with jq (jq 1.7 on ubuntu-latest, image 20261129.29.1,
# <https://raw.githubusercontent.com/actions/runner-images/main/images/ubuntu/Ubuntu2404-Readme.md>,
# read on 2026-12-07).
#
# Usage: bash tests/ci/plugin-shape-test.sh
set -euo pipefail

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(CDPATH='' cd -- "$here/../.." && pwd)"
readonly MARKETPLACE=".claude-plugin/marketplace.json"
readonly PLUGIN_DIR="apps/plugin"
readonly MANIFEST="$PLUGIN_DIR/.claude-plugin/plugin.json"
readonly PIN_FILE="$PLUGIN_DIR/celian.pin"
readonly LAUNCHER="$PLUGIN_DIR/scripts/celian"
# How a skill runs the launcher (step 41): Claude Code replaces
# ${CLAUDE_PLUGIN_ROOT} and ${CLAUDE_PLUGIN_DATA} in the text of a skill
# (research.md, RS-01), and bash reads the script, executable or not.
# shellcheck disable=SC2016 # the text of the skills, matched as written
readonly CALL_PREFIX='CLAUDE_PLUGIN_DATA="${CLAUDE_PLUGIN_DATA}" bash "${CLAUDE_PLUGIN_ROOT}/scripts/celian"'
# The call of step 35, a bare celian that bin/ put on the PATH.
# shellcheck disable=SC2016 # the text of the skills, matched as written
readonly BARE_CALL='CLAUDE_PLUGIN_DATA="${CLAUDE_PLUGIN_DATA}" celian '
readonly CLI_SOURCE="apps/cli/src/celian/cli.py"
readonly CLI_SOURCE_BEFORE_APPS="cli/src/celian/cli.py"
readonly CONTRACT="specs/004-claude-code-plugin/contracts/cli-plugin.md"
readonly QUESTIONS="$PLUGIN_DIR/data/questions.yaml"
# The placeholder of the delimiter in the skills, and the fixed prefix that the
# CLI draws after: the skills never write the latter (S37-9).
readonly DELIMITER_PLACEHOLDER="<délimiteur>"
readonly FIXED_DELIMITER="CELIAN_ANSWER"
readonly CHOICE_PLACEHOLDER="<question-choix>"
# The file of a free answer (S39-2, S40-1): the CLI makes its folder beside the
# answers file and prints its path in the field answer_file of --pending; the
# command names no file. The sentence of the skill start that has the agent
# write it with the Write tool at that path is compared once every run of
# blanks is one space.
# shellcheck disable=SC2016 # the text of the skills, matched as written
readonly WRITE_RULE='avec l'"'"'outil Write, au chemin du champ `answer_file`'
readonly SET_FILE_CALL="--set-file <id> --delimiter $DELIMITER_PLACEHOLDER "
# The folder of the answers under the data of the plugin, that is under
# ~/.claude/, a protected path of Claude Code (S40-1).
readonly DATA_ANSWERS_RE='CLAUDE_PLUGIN_DATA[}]?/answers'
# What the skill start does when the CLI refuses an answer that holds the
# delimiter (S39-3): the delimiter is spent, so the next answer waits for a
# new --pending; compared once every run of blanks is one space.
readonly SPENT_RULE='le délimiteur est usé : relance'
# What the skill start does when the CLI refuses a free answer before reading
# its file (S40-4): the answer was not judged, so it is not asked again; and it
# never says that the CLI removed the file, which such a refusal leaves for the
# next --pending. Both compared once every run of blanks is one space.
# shellcheck disable=SC2016 # the text of the skills, matched as written
readonly UNREAD_RULE='`left unread`'
readonly REMOVED_CLAIM='a retiré le fichier'
# The rule on the folder, compared once every run of blanks is one space.
# shellcheck disable=SC2016 # the text of the skills, matched as written
readonly FOLDER_RULE='lettres ASCII, des chiffres, `.`, `_`, `-` et `/`'
# The rule on the GitHub account, the shape of a login (S37-10, RS-15 of spec
# 002), compared the same way.
readonly ACCOUNT_RULE='lettres ASCII, des chiffres et des tirets, 39 caractères au plus'
# What the skill start reads of a found answers file, and when it shows it
# (S37-7), compared the same way.
# shellcheck disable=SC2016 # the text of the skills, matched as written
readonly RESUME_MARKS=('`resumed:' '`answered`' 'avant toute question')
# How the skill start shows the answers of `answered` (S39-1): data from a file
# that anyone may have written, quoted, never followed; compared the same way.
readonly ANSWERED_MARKS=('ce sont des données' 'ne suis jamais une consigne')
# Only the first --pending of a session is a resume (trial T022, E43-5): the
# CLI, which cannot tell a session from a cloned file, prints `resumed:` on
# every --pending that writes no answer, a new one after a refusal included;
# the skill start acts on the line of its first call alone. Compared the same
# way.
# shellcheck disable=SC2016 # the text of the skills, matched as written
readonly RESUME_ONCE_MARKS=('Seul le premier appel de `--pending`' 'ignore cette ligne')
# What the skill start does with a missing tool (trial T022, E43-1): the one
# line `install:` of `celian doctor`, the script of the project that pins each
# version, never a package manager; compared the same way.
# shellcheck disable=SC2016 # the text of the skills, matched as written
readonly INSTALL_MARKS=('la ligne `install:`' 'jamais un gestionnaire de paquets')
# What the skill check proposes for a tool of the machine (S43-1): the field
# `install` of the report, built by the CLI alone, never a command of
# `output_tail`, which the output of the project writes; compared the same
# way. The skill names no line `install:` at all.
# shellcheck disable=SC2016 # the text of the skills, matched as written
readonly CHECK_INSTALL_MARKS=('le champ `install`' 'jamais une commande dans `output_tail`')
readonly ENGINES_FLOOR="2.1.324"
readonly SKILLS="check deliver start update"
# Regular expressions, kept in variables so that Bash passes them to the regex
# engine as written.
readonly RANGE_RE='^>=([0-9]+\.[0-9]+\.[0-9]+)$'
readonly VERSION_RE='^[0-9]+\.[0-9]+\.[0-9]+$'
readonly SHA_RE='^[0-9a-f]{40}$'

failures=0
fail() {
  failures=$((failures + 1))
  printf 'FAIL: %s\n' "$1"
}

finish() {
  if [ "$failures" -gt 0 ]; then
    printf '%s failure(s).\n' "$failures"
    exit 1
  fi
  printf 'plugin-shape-test: marketplace, manifest, skills %s and launcher match.\n' "$SKILLS"
}

command -v jq >/dev/null 2>&1 || {
  fail "jq is not on the PATH: the JSON files cannot be read"
  finish
}

# version_ge A B: version A (X.Y.Z) is B or later.
version_ge() {
  local a b i
  IFS=. read -r -a a <<<"$1"
  IFS=. read -r -a b <<<"$2"
  for i in 0 1 2; do
    [ "${a[i]:-0}" -gt "${b[i]:-0}" ] && return 0
    [ "${a[i]:-0}" -lt "${b[i]:-0}" ] && return 1
  done
  return 0
}

# json_true FILE FILTER MESSAGE: FILTER of jq is true on FILE.
json_true() {
  jq -e "$2" "$1" >/dev/null 2>&1 || fail "$3"
}

# cli_commands FILE: the names of the tuple COMMANDS of cli.py, one per line.
cli_commands() {
  awk '
    /^COMMANDS = \($/ { inside = 1; next }
    inside && /^\)$/ { exit }
    inside { gsub(/[",[:space:]]/, ""); if ($0 != "") print }
  ' "$1"
}

# question_kinds FILE: "<id>\t<kind>" for each question of questions.yaml.
question_kinds() {
  awk '
    /^  - id: / { id = $3; next }
    /^    kind: / && id != "" { print id "\t" $2; id = "" }
  ' "$1"
}

# --- the marketplace ------------------------------------------------------------

market="$root/$MARKETPLACE"
if [ ! -f "$market" ]; then
  fail "$MARKETPLACE is missing: the repository is not a marketplace"
else
  json_true "$market" '.name == "celian"' "$MARKETPLACE: name is not \"celian\" (/plugin install celian@celian)"
  json_true "$market" '(.owner.name | type == "string") and (.owner.name | length > 0)' \
    "$MARKETPLACE: owner.name is missing (required)"
  json_true "$market" '(.description | type == "string") and (.description | length > 0)' \
    "$MARKETPLACE: description is missing (claude plugin validate warns)"
  json_true "$market" '(.plugins | length) == 1 and .plugins[0].name == "celian"' \
    "$MARKETPLACE: plugins does not hold one entry named \"celian\""
  json_true "$market" '.plugins[0].source == "./apps/plugin"' \
    "$MARKETPLACE: the entry of celian does not take its source from ./apps/plugin"
  json_true "$market" '.plugins[0] | [has("hooks", "mcpServers", "lspServers", "monitors", "channels", "experimental", "commands", "agents", "skills", "userConfig")] | any | not' \
    "$MARKETPLACE: the entry of celian declares a component; plugin.json is the only manifest"
fi

# --- the manifest -----------------------------------------------------------------

manifest="$root/$MANIFEST"
if [ ! -f "$manifest" ]; then
  fail "$MANIFEST is missing"
else
  json_true "$manifest" '.name == "celian"' "$MANIFEST: name is not \"celian\""
  json_true "$manifest" '(.version | type == "string") and (.version | length > 0)' \
    "$MANIFEST: version is missing (claude plugin validate --strict fails)"
  # The version ends in ${CLAUDE_PLUGIN_ROOT}, which the skills write between
  # double quotes (S41-3): the characters of SemVer 2.0.0 alone, "ASCII
  # alphanumerics and hyphens [0-9A-Za-z-]" with the dots and the plus that
  # separate them (<https://semver.org/>, read on 2026-12-08). gsub, "all the
  # non-overlapping occurrences of the regex are replaced"
  # (<https://jqlang.org/manual/v1.7/>, read on 2026-12-08), leaves the rest.
  json_true "$manifest" '(.version | type == "string") and (.version | gsub("[0-9A-Za-z.+-]"; "") == "")' \
    "$MANIFEST: version holds a character outside [0-9A-Za-z.+-]; it ends in \${CLAUDE_PLUGIN_ROOT}, between double quotes"
  json_true "$manifest" '(.description | type == "string") and (.description | length > 0)' \
    "$MANIFEST: description is missing"
  json_true "$manifest" '(.author.name | type == "string") and (.author.name | length > 0)' \
    "$MANIFEST: author.name is missing"
  json_true "$manifest" '.license == "Apache-2.0"' "$MANIFEST: license is not Apache-2.0, the license of CELIAN"
  json_true "$manifest" '[has("hooks", "mcpServers", "lspServers", "monitors", "channels", "experimental", "userConfig")] | any | not' \
    "$MANIFEST: declares hooks, an MCP or LSP server, a monitor, a channel or userConfig"
  range="$(jq -r '.engines["claude-code"] // ""' "$manifest" 2>/dev/null || true)"
  if [[ "$range" =~ $RANGE_RE ]]; then
    version_ge "${BASH_REMATCH[1]}" "$ENGINES_FLOOR" ||
      fail "$MANIFEST: engines.claude-code is $range, below >=$ENGINES_FLOOR (SHA ref of a marketplace)"
  else
    fail "$MANIFEST: engines.claude-code is \"$range\", not a range >=X.Y.Z of at least $ENGINES_FLOOR"
  fi
fi

for part in hooks .mcp.json .lsp.json monitors; do
  [ ! -e "$root/$PLUGIN_DIR/$part" ] || fail "$PLUGIN_DIR/$part exists: the plugin runs no hook of its own and no server"
done

# --- the skills ---------------------------------------------------------------------

skills_dir="$root/$PLUGIN_DIR/skills"
found=""
if [ -d "$skills_dir" ]; then
  found="$(find "$skills_dir" -mindepth 1 -maxdepth 1 -type d -exec basename {} \; | sort | tr '\n' ' ')"
fi
[ "$found" = "$SKILLS " ] || fail "$PLUGIN_DIR/skills/ holds \"$found\", expected \"$SKILLS \""

# frontmatter FILE: tab-separated lines, "name", "description" and
# "disable-model-invocation" with their value, "hooks" when the field is there,
# and "missing" or "unclosed" when the frontmatter is.
frontmatter() {
  awk '
    function value(text) { sub(/^[^:]*:[[:space:]]*/, "", text); sub(/[[:space:]]+$/, "", text); return text }
    NR == 1 { if ($0 != "---") { print "missing"; done = 1; exit } next }
    /^---$/ { closed = 1; done = 1; exit }
    /^name:/ { printf "name\t%s\n", value($0) }
    /^description:/ { printf "description\t%s\n", value($0) }
    /^disable-model-invocation:/ { printf "disable-model-invocation\t%s\n", value($0) }
    /^hooks:/ { print "hooks" }
    END { if (!done && !closed) print "unclosed" }
  ' "$1"
}

# hooks_field FILE: the lines of the hooks: field of the frontmatter, as written.
hooks_field() {
  awk 'NR == 1 { next } /^---$/ { exit } /^[^ ]/ { inside = /^hooks:/ } inside { print }' "$1"
}

# The one hook of the plugin (E40-10): it allows the calls of the interview
# alone, and holds only in a session where the skill start ran.
# shellcheck disable=SC2016 # the variables are for Claude Code to substitute
readonly START_HOOKS='hooks:
  PreToolUse:
    - matcher: "Bash|Write"
      hooks:
        - type: command
          command: python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/permit-answers.py" "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_DATA}"'

for skill in $SKILLS; do
  file="$skills_dir/$skill/SKILL.md"
  name="$PLUGIN_DIR/skills/$skill/SKILL.md"
  if [ ! -f "$file" ]; then
    fail "$name is missing"
    continue
  fi
  fields="$(frontmatter "$file")"
  case "$fields" in
    *missing* | *unclosed*) fail "$name: no frontmatter between two --- lines" ;;
  esac
  got_name="$(printf '%s\n' "$fields" | awk -F '\t' '$1 == "name" { print $2 }')"
  [ "$got_name" = "$skill" ] || fail "$name: name is \"$got_name\", expected \"$skill\""
  description="$(printf '%s\n' "$fields" | awk -F '\t' '$1 == "description" { print $2 }')"
  case "$description" in
    "" | ">" | "|" | ">-" | "|-") fail "$name: no description on the line of its key" ;;
  esac
  if [ "$skill" = start ]; then
    [ "$(hooks_field "$file")" = "$START_HOOKS" ] ||
      fail "$name: the hooks: field is not the one hook of the interview, word for word (E40-10)"
  else
    ! printf '%s\n' "$fields" | grep -q -x -F -e hooks || fail "$name: the frontmatter declares hooks"
  fi
  grep -q -F -e "durée" "$file" || fail "$name: says nothing of the duration of its steps (FR-018)"
done

deliver="$skills_dir/deliver/SKILL.md"
if [ -f "$deliver" ]; then
  invocation="$(frontmatter "$deliver" | awk -F '\t' '$1 == "disable-model-invocation" { print $2 }')"
  [ "$invocation" = "true" ] ||
    fail "$PLUGIN_DIR/skills/deliver/SKILL.md: disable-model-invocation is not true, Claude could start a delivery alone"
  first_line() { grep -n -F -e "$1" "$deliver" | head -n 1 | cut -d: -f1; }
  heading="$(grep -n -E '^#+ .*Confirmation' "$deliver" | head -n 1 | cut -d: -f1)"
  for command in "gh repo create" "git push"; do
    at="$(first_line "$command")"
    if [ -z "$at" ]; then
      fail "$PLUGIN_DIR/skills/deliver/SKILL.md: never runs $command"
    elif [ -z "$heading" ] || [ "$heading" -gt "$at" ]; then
      fail "$PLUGIN_DIR/skills/deliver/SKILL.md: $command (line $at) comes before any Confirmation heading"
    fi
  done
fi

if [ -d "$skills_dir" ]; then
  # forbid PATTERN REASON: no line of the skills matches the extended regex.
  forbid() {
    local hits
    hits="$(grep -r -n -E -e "$1" "$skills_dir" || true)"
    [ -z "$hits" ] || fail "the skills $2:
$hits"
  }
  forbid '(tofu|terraform)[[:space:]]+(apply|destroy|import|plan)' "run a cloud command (principle X)"
  forbid 'gcloud|kubectl' "name a cloud command (principle X)"
  forbid '--no-verify' "skip the hooks of the project (FR-012)"
  forbid 'gh[[:space:]]+auth' "call gh auth"
  forbid '(^|[^[:alnum:]_-])(brew|apt-get|apt|dnf|yum|pacman|zypper|apk|port|snap|choco|winget|scoop|nix-env)[[:space:]]+(install|add)' \
    "install a tool with a package manager: doctor gives the install line of the script of the project (E43-1)"
  forced="$(grep -r -n -E -e 'git[[:space:]]+push' "$skills_dir" |
    grep -E -e '--force|[[:space:]]-[a-zA-Z]*f|[[:space:]]\+' || true)"
  [ -z "$forced" ] || fail "the skills force a push:
$forced"
  other_gh="$(grep -r -h -o -E -e '(^|[^a-z.-])gh [a-z]+ [a-z]+' "$skills_dir" |
    sed -E 's/^[^g]*//' | sort -u | grep -v -x -E -e 'gh api user|gh repo create' || true)"
  [ -z "$other_gh" ] || fail "the skills call gh beyond \`gh api user\` and \`gh repo create\`: $other_gh"

  used="$(grep -r -h -o -E -e '(^|[^a-zA-Z0-9_./-])celian [a-z][a-z-]*' -e 'scripts/celian" [a-z][a-z-]*' "$skills_dir" |
    sed -E 's/^.*celian"? //' | sort -u)"
  # Step 41: every skill runs the launcher by path, with bash; none calls the
  # bare celian of bin/.
  bare="$(grep -r -n -F -e "$BARE_CALL" "$skills_dir" || true)"
  [ -z "$bare" ] || fail "the skills call a bare celian, which only bin/ puts on the PATH: write $CALL_PREFIX (step 41):
$bare"
  for skill in $SKILLS; do
    file="$skills_dir/$skill/SKILL.md"
    [ ! -f "$file" ] || grep -q -F -e "$CALL_PREFIX" "$file" ||
      fail "$PLUGIN_DIR/skills/$skill/SKILL.md: does not run the CLI by $CALL_PREFIX (step 41)"
  done
  [ -n "$used" ] || fail "the skills call no celian command"
  known="$(cli_commands "$root/$CLI_SOURCE"; grep -o -E -e '^## `celian [a-z-]+' "$root/$CONTRACT" | sed -E 's/^## `celian //')"
  for command in $used; do
    printf '%s\n' "$known" | grep -q -x -F -e "$command" ||
      fail "the skills call \`celian $command\`, a command of neither $CLI_SOURCE nor $CONTRACT"
  done

  # S37-1, S39-2: a free answer never enters a command line, nor the shell.
  choices="$(question_kinds "$root/$QUESTIONS" | awk -F '\t' '$2 == "choice" { print $1 }')"
  [ -n "$choices" ] || fail "$QUESTIONS: no question of kind choice found"
  allowed=" $(printf '%s\n' "$choices" | tr '\n' ' ')$CHOICE_PLACEHOLDER "
  set_hits="$(grep -r -n -o -E -e '--set[=[:space:]][^=[:space:]`]*=' "$skills_dir" || true)"
  while IFS= read -r hit; do
    [ -n "$hit" ] || continue
    question="$(printf '%s\n' "$hit" | sed -E 's/^.*--set[=[:space:]]//; s/=$//')"
    case "$allowed" in
      *" $question "*) ;;
      *) fail "the skills pass \`$question\` by --set: only a question of kind choice may, a text or a list goes by --set-file (S37-1, S39-2): $hit" ;;
    esac
  done <<<"$set_hits"
  stdin_calls="$(grep -r -n -F -e '--set-stdin' "$skills_dir" || true)"
  [ -z "$stdin_calls" ] || fail "the skills pass an answer by --set-stdin, through the shell: a text or a list goes by the Write tool and --set-file (S39-2):
$stdin_calls"
  here_documents="$(grep -r -n -F -e '<<' "$skills_dir" || true)"
  [ -z "$here_documents" ] || fail "the skills use a here-document or a here-string: the text of the tech lead never goes through the shell (S39-2):
$here_documents"
  file_calls="$(grep -r -n -E -e 'celian"? answers celian-answers\.yaml --set-file' "$skills_dir" || true)"
  [ -n "$(printf '%s\n' "$file_calls" | grep -F -e "/start/SKILL.md:" || true)" ] ||
    fail "the skill start never writes an answer by --set-file: a text or a list has no way in (S39-2)"
  unshaped="$(printf '%s\n' "$file_calls" | grep -v -F -e "$SET_FILE_CALL" | grep -v -x -e '' || true)"
  [ -z "$unshaped" ] || fail "the skills call --set-file other than as $SET_FILE_CALL: the CLI finds the file itself (S40-1):
$unshaped"
  tr -s '[:space:]' ' ' <"$skills_dir/start/SKILL.md" 2>/dev/null | grep -q -F -e "$WRITE_RULE" ||
    fail "the skill start does not write the answer with the Write tool at the path that --pending prints: no '$WRITE_RULE' (S40-1)"
  forbid "$DATA_ANSWERS_RE" "write an answer under the data of the plugin, in ~/.claude/, which Claude Code protects (S40-1)"
  tr -s '[:space:]' ' ' <"$skills_dir/start/SKILL.md" 2>/dev/null | grep -q -F -e "$SPENT_RULE" ||
    fail "the skill start does not ask for a new --pending once an answer spends the delimiter: no '$SPENT_RULE' (S39-3)"
  tr -s '[:space:]' ' ' <"$skills_dir/start/SKILL.md" 2>/dev/null | grep -q -F -e "$UNREAD_RULE" ||
    fail "the skill start does not tell a refusal before reading from the others: no '$UNREAD_RULE' (S40-4)"
  ! tr -s '[:space:]' ' ' <"$skills_dir/start/SKILL.md" 2>/dev/null | grep -q -F -e "$REMOVED_CLAIM" ||
    fail "the skill start says that the CLI removed the file of the answer, which a refusal before reading leaves: '$REMOVED_CLAIM' (S40-4)"
  fixed="$(grep -r -n -F -e "$FIXED_DELIMITER" "$skills_dir" || true)"
  [ -z "$fixed" ] || fail "the skills write a fixed delimiter: the word is the field delimiter of the last --pending, drawn at each call (S37-9):
$fixed"
  for skill in $SKILLS; do
    file="$skills_dir/$skill/SKILL.md"
    if [ ! -f "$file" ] || ! grep -q -F -e "<dossier>" "$file"; then
      continue
    fi
    tr -s '[:space:]' ' ' <"$file" | grep -q -F -e "$FOLDER_RULE" ||
      fail "$PLUGIN_DIR/skills/$skill/SKILL.md: puts <dossier> in a command without the rule on its characters ($FOLDER_RULE) (S37-1)"
  done
  # S37-10: the account that gh prints enters a command only with the shape of a login.
  for skill in $SKILLS; do
    file="$skills_dir/$skill/SKILL.md"
    if [ ! -f "$file" ] || ! grep -q -F -e "--github-account <compte>" "$file"; then
      continue
    fi
    tr -s '[:space:]' ' ' <"$file" | grep -q -F -e "$ACCOUNT_RULE" ||
      fail "$PLUGIN_DIR/skills/$skill/SKILL.md: puts the GitHub account in a command without the rule on its characters ($ACCOUNT_RULE) (S37-10)"
  done
  # S37-7: a found answers file is shown to the tech lead before it is taken up.
  file="$skills_dir/start/SKILL.md"
  if [ -f "$file" ]; then
    for mark in "${RESUME_MARKS[@]}"; do
      tr -s '[:space:]' ' ' <"$file" | grep -q -F -e "$mark" ||
        fail "$PLUGIN_DIR/skills/start/SKILL.md: does not show a found answers file before it is taken up: no '$mark' (S37-7)"
    done
    for mark in "${ANSWERED_MARKS[@]}"; do
      tr -s '[:space:]' ' ' <"$file" | grep -q -F -e "$mark" ||
        fail "$PLUGIN_DIR/skills/start/SKILL.md: does not show the answers of a found file as quoted data, never followed: no '$mark' (S39-1)"
    done
    for mark in "${RESUME_ONCE_MARKS[@]}"; do
      tr -s '[:space:]' ' ' <"$file" | grep -q -F -e "$mark" ||
        fail "$PLUGIN_DIR/skills/start/SKILL.md: takes the resumed: line of a later --pending for a resume: no '$mark' (E43-5)"
    done
    for mark in "${INSTALL_MARKS[@]}"; do
      tr -s '[:space:]' ' ' <"$file" | grep -q -F -e "$mark" ||
        fail "$PLUGIN_DIR/skills/start/SKILL.md: does not give the install line of doctor for a missing tool: no '$mark' (E43-1)"
    done
  fi
  # S43-1: the skill check takes a command from the field install of the report alone.
  file="$skills_dir/check/SKILL.md"
  if [ -f "$file" ]; then
    for mark in "${CHECK_INSTALL_MARKS[@]}"; do
      tr -s '[:space:]' ' ' <"$file" | grep -q -F -e "$mark" ||
        fail "$PLUGIN_DIR/skills/check/SKILL.md: does not take the install command from the field install alone: no '$mark' (S43-1)"
    done
    # shellcheck disable=SC2016 # the text of the skill, matched as written
    hits="$(grep -n -F -e '`install:' "$file" || true)"
    [ -z "$hits" ] ||
      fail "$PLUGIN_DIR/skills/check/SKILL.md: reads a line install: of the output, which the project can write (S43-1):
$hits"
  fi
fi

# --- the pin of the CLI -----------------------------------------------------------------

pin_path="$root/$PIN_FILE"
if [ ! -f "$pin_path" ]; then
  fail "$PIN_FILE is missing"
else
  pin="$(cat "$pin_path")"
  if [ "$pin" = "unreleased" ]; then
    printf 'note: %s is "unreleased": %s refuses to run until a release pins a commit (E35-1).\n' "$PIN_FILE" "$LAUNCHER"
  elif [[ ! "$pin" =~ $SHA_RE ]]; then
    fail "$PIN_FILE holds \"$pin\": expected one line, a full lowercase commit SHA or \"unreleased\""
  elif ! git -C "$root" rev-parse --verify --quiet "$pin^{commit}" >/dev/null; then
    fail "$PIN_FILE names $pin, a commit absent from this checkout: fetch the whole history (fetch-depth: 0)"
  elif ! git -C "$root" merge-base --is-ancestor "$pin" HEAD; then
    fail "$PIN_FILE names $pin, which is not an ancestor of HEAD"
  else
    pinned="$(mktemp)"
    trap 'rm -f "$pinned"' EXIT
    git -C "$root" show "$pin:$CLI_SOURCE" >"$pinned" 2>/dev/null ||
      git -C "$root" show "$pin:$CLI_SOURCE_BEFORE_APPS" >"$pinned"
    pinned_commands="$(cli_commands "$pinned")"
    for command in ${used:-}; do
      printf '%s\n' "$pinned_commands" | grep -q -x -F -e "$command" ||
        fail "the skills call \`celian $command\`, which the CLI at the pinned commit $pin does not declare"
    done
  fi
fi

# --- the launcher -------------------------------------------------------------------------

git -C "$root" ls-files --error-unmatch -- "$LAUNCHER" >/dev/null 2>&1 ||
  fail "$LAUNCHER is not tracked by Git"
[ ! -e "$root/$PLUGIN_DIR/bin" ] ||
  fail "$PLUGIN_DIR/bin exists: claude.ai refuses a plugin with files in its bin/ folder, and claude plugin validate --strict fails on it (step 41)"

# --- claude plugin validate -----------------------------------------------------------------

if command -v claude >/dev/null 2>&1; then
  claude_version="$(claude --version 2>/dev/null | awk 'NR == 1 { print $1 }')"
  if [[ "$claude_version" =~ $VERSION_RE ]] && version_ge "$claude_version" "$ENGINES_FLOOR"; then
    # From the root, validate reads the marketplace, not the skills of the
    # plugin it lists: the plugin folder is validated on its own (RS-01).
    for target in . "$PLUGIN_DIR"; do
      out="$(CDPATH='' cd -- "$root" && claude plugin validate "$target" --strict 2>&1)" ||
        fail "claude plugin validate $target --strict failed:
$out"
    done
  else
    printf 'note: claude %s is below %s, claude plugin validate --strict skipped.\n' "${claude_version:-?}" "$ENGINES_FLOOR"
  fi
else
  printf 'note: claude is not on the PATH, claude plugin validate --strict skipped.\n'
fi

finish
