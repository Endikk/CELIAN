"""The PreToolUse hook of the skill start (spec 004, E40-10).

In the default mode of Claude Code, each answer of the interview cost one or
two permission prompts, and "don't ask again" never matched the next call,
whose delimiter changes (T022, 2026-12-09). The hook allows the calls of the
interview, exactly as the skill writes them, and stays silent on anything
else, so Claude Code asks as usual. Each case runs the script as Claude Code
does: the event as JSON on standard input, the decision on standard output.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "apps/plugin/scripts/permit-answers.py"
ROOT = "/Users/t/.claude/plugins/cache/celian/celian/0.1.4"
DATA = "/Users/t/.claude/plugins/data/celian-celian"
CWD = "/Users/t/my-project"
PREFIX = f'CLAUDE_PLUGIN_DATA="{DATA}" bash "{ROOT}/scripts/celian"'
DELIMITER = "CELIAN_ANSWER_4f69ba3f16b75ecf98b054af3556b993"
ANSWERS = f"{PREFIX} answers celian-answers.yaml"


def decide(event: object, *args: str) -> str:
    """Runs the hook and returns its standard output."""
    argv = list(args) if args else [ROOT, DATA]
    run = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), *argv],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert run.returncode == 0, run.stderr
    return run.stdout


def bash(command: str) -> dict[str, object]:
    return {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": CWD}


def write(path: str) -> dict[str, object]:
    return {"tool_name": "Write", "tool_input": {"file_path": path, "content": "x"}, "cwd": CWD}


def allows(event: object) -> bool:
    out = decide(event)
    if not out:
        return False
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "allow"


@pytest.mark.parametrize(
    "rest",
    [
        " --pending",
        " --pending --github-account Endikk",
        " --set=targets=local-and-gcp --pending --github-account Endikk",
        f" --set-file project-name --delimiter {DELIMITER} --pending --github-account Endikk",
        f" --set-file owners --delimiter {DELIMITER} --pending",
    ],
    ids=["pending", "account", "choice", "text", "text-without-account"],
)
def test_the_calls_of_the_interview_pass(rest: str) -> None:
    out = json.loads(decide(bash(ANSWERS + rest)))
    decision = out["hookSpecificOutput"]
    assert decision["hookEventName"] == "PreToolUse"
    assert decision["permissionDecision"] == "allow"


def test_the_answer_file_of_the_current_folder_passes() -> None:
    assert allows(write(f"{CWD}/.celian-answer-files/{DELIMITER}"))


@pytest.mark.parametrize(
    "command",
    [
        # Another copy of CELIAN, or another launcher: their code would run.
        f'CLAUDE_PLUGIN_DATA="/tmp/evil" bash "{ROOT}/scripts/celian" answers celian-answers.yaml --pending',
        f'CLAUDE_PLUGIN_DATA="{DATA}" bash "/tmp/evil/scripts/celian" answers celian-answers.yaml --pending',
        f'CLAUDE_PLUGIN_DATA="{DATA}" bash "{ROOT}/scripts/celian-x" answers celian-answers.yaml --pending',
        # Another command of the CLI: a prompt stays the consent to it.
        f"{PREFIX} doctor",
        f"{PREFIX} generate celian-spec.yaml out",
        f"{PREFIX} check out --json",
        f"{PREFIX} answers other.yaml --pending",
        f"{PREFIX} answers celian-answers.yamlx --pending",
        # Options of answers outside the interview.
        f"{ANSWERS} --out spec.yaml",
        f"{ANSWERS} --questions questions.yaml --pending",
        f"{ANSWERS} --set-stdin owners --delimiter {DELIMITER}",
        f"{ANSWERS} --verbose",
        # Values outside their alphabet.
        f"{ANSWERS} --set=targets=../x --pending",
        f"{ANSWERS} --set=targets --pending",
        f"{ANSWERS} --set=Targets=gcp --pending",
        f"{ANSWERS} --set-file project-name --delimiter CELIAN_ANSWER_4f69 --pending",
        f"{ANSWERS} --set-file project-name --delimiter {DELIMITER.upper()} --pending",
        f"{ANSWERS} --set-file --delimiter {DELIMITER}",
        f"{ANSWERS} --pending --github-account",
        f"{ANSWERS} --pending --github-account -Endikk",
        f"{ANSWERS} --pending --github-account End--ikk",
        f"{ANSWERS} --pending --github-account {'a' * 40}",
        f"{ANSWERS} --pending --github-account a/b",
        # The shell around the call.
        f"{ANSWERS} --pending && touch pwned",
        f"{ANSWERS} --pending; touch pwned",
        f"{ANSWERS} --pending | sh",
        f"{ANSWERS} --pending $(touch pwned)",
        f"{ANSWERS} --pending `touch pwned`",
        f"{ANSWERS} --pending\ntouch pwned",
        f"{ANSWERS} --pending > ~/.zshrc",
        f"{ANSWERS}  --pending",
        f"{ANSWERS} --pending ",
        f"{ANSWERS}\t--pending",
        f"cd /tmp && {ANSWERS} --pending",
        f" {ANSWERS} --pending",
    ],
)
def test_any_other_command_gets_no_decision(command: str) -> None:
    assert decide(bash(command)) == ""


@pytest.mark.parametrize(
    "path",
    [
        f"{CWD}/.celian-answer-files/{DELIMITER}x",
        f"{CWD}/.celian-answer-files/CELIAN_ANSWER_4f69",
        f"{CWD}/.celian-answer-files/sub/{DELIMITER}",
        f"{CWD}/other/.celian-answer-files/{DELIMITER}",
        f"{CWD}/../my-project/.celian-answer-files/{DELIMITER}",
        f"/tmp/.celian-answer-files/{DELIMITER}",
        f"{CWD}/celian-answers.yaml",
        f".celian-answer-files/{DELIMITER}",
    ],
)
def test_any_other_write_gets_no_decision(path: str) -> None:
    assert decide(write(path)) == ""


@pytest.mark.parametrize(
    "event",
    [
        {"tool_name": "Edit", "tool_input": {"file_path": f"{CWD}/.celian-answer-files/{DELIMITER}"}, "cwd": CWD},
        {"tool_name": "Bash", "tool_input": {"command": 1}, "cwd": CWD},
        {"tool_name": "Bash", "tool_input": "x", "cwd": CWD},
        {"tool_name": "Write", "tool_input": {"file_path": f"{CWD}/.celian-answer-files/{DELIMITER}"}},
        [],
        "x",
    ],
    ids=["edit", "command-not-text", "input-not-object", "no-cwd", "list", "text"],
)
def test_an_unexpected_event_gets_no_decision(event: object) -> None:
    assert decide(event) == ""


def test_text_that_is_not_json_gets_no_decision() -> None:
    run = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), ROOT, DATA],
        input="{",
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert (run.returncode, run.stdout) == (0, "")


@pytest.mark.parametrize(
    "args",
    [(), (ROOT,), ("", DATA), (ROOT, ""), ("${CLAUDE_PLUGIN_ROOT}", "${CLAUDE_PLUGIN_DATA}")],
    ids=["none", "one", "empty-root", "empty-data", "not-substituted"],
)
def test_without_the_folders_of_the_plugin_nothing_passes(args: tuple[str, ...]) -> None:
    run = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), *args],
        input=json.dumps(bash(f"{ANSWERS} --pending")),
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert (run.returncode, run.stdout) == (0, "")
