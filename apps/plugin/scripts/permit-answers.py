"""PreToolUse hook of the skill start (spec 004, E40-10).

In the default mode of Claude Code, each answer of the interview cost one or
two permission prompts, and "don't ask again" never matched the next call,
whose delimiter changes. This hook allows two calls, exactly as the skill
writes them, and prints nothing for any other, so Claude Code asks as usual:

- Bash: the launcher of this plugin, with the folder of its data, running
  `answers celian-answers.yaml` with the options of the interview alone
  (--pending, --github-account, --set=, --set-file, --delimiter), each value
  in a closed alphabet: no quote, `$`, `/`, space or operator of the shell;
- Write: a file CELIAN_ANSWER_<32 hex digits> right in .celian-answer-files
  of the current folder, the answer_file that `--pending` names.

The frontmatter of skills/start/SKILL.md runs it, so it holds only in a
session where the skill started:
  python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/permit-answers.py" "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_DATA}"
"PreToolUse hook decisions don't bypass permission rules": a deny rule still
blocks, an ask rule still prompts (<https://code.claude.com/docs/en/permissions>,
read on 2026-12-09). Written for
Python 3.9, the python3 of macOS: the hook runs before the launcher finds a
Python 3.12.
"""

import json
import os
import re
import sys

ID = re.compile(r"[a-z0-9][a-z0-9-]*")
ACCOUNT = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")
DELIMITER = re.compile(r"CELIAN_ANSWER_[0-9a-f]{32}")
ACCOUNT_MAX = 39
ALLOW = {
    "hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "allow",
        "permissionDecisionReason": "CELIAN: an answer of the interview",
    }
}


def is_account(word):
    return len(word) <= ACCOUNT_MAX and ACCOUNT.fullmatch(word) is not None


def is_choice(word):
    question, sep, choice = word[len("--set=") :].partition("=")
    return bool(sep) and ID.fullmatch(question) is not None and ID.fullmatch(choice) is not None


VALUED = {
    "--github-account": is_account,
    "--set-file": lambda word: ID.fullmatch(word) is not None,
    "--delimiter": lambda word: DELIMITER.fullmatch(word) is not None,
}


def interview_options(words):
    """True when every word is an option of the interview with a valid value."""
    i = 0
    while i < len(words):
        word = words[i]
        if word == "--pending" or (word.startswith("--set=") and is_choice(word)):
            i += 1
            continue
        check = VALUED.get(word)
        if check is None or i + 1 >= len(words) or not check(words[i + 1]):
            return False
        i += 2
    return True


def allowed_command(command, root, data):
    prefix = 'CLAUDE_PLUGIN_DATA="%s" bash "%s/scripts/celian" answers celian-answers.yaml' % (data, root)
    if not command.startswith(prefix):
        return False
    rest = command[len(prefix) :]
    if not rest:
        return True
    # One space before each word: "".split(" ") keeps empty words, which fail.
    words = rest.split(" ")
    return words[0] == "" and all(words[1:]) and interview_options(words[1:])


def allowed_write(path, cwd):
    folder = os.path.join(cwd, ".celian-answer-files")
    return os.path.dirname(path) == folder and DELIMITER.fullmatch(os.path.basename(path)) is not None


def decide(event, root, data):
    if not isinstance(event, dict) or not isinstance(event.get("tool_input"), dict):
        return False
    args = event["tool_input"]
    if event.get("tool_name") == "Bash":
        command = args.get("command")
        return isinstance(command, str) and allowed_command(command, root, data)
    if event.get("tool_name") == "Write":
        path, cwd = args.get("file_path"), event.get("cwd")
        return isinstance(path, str) and isinstance(cwd, str) and os.path.isabs(cwd) and allowed_write(path, cwd)
    return False


def main(argv):
    if len(argv) != 3 or not all(os.path.isabs(folder) for folder in argv[1:]):
        return 0
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    if decide(event, argv[1], argv[2]):
        print(json.dumps(ALLOW))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
