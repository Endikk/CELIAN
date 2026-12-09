"""The PreToolUse hook of the skill start (spec 004, E40-10, S50-1 to S50-5).

In the default mode of Claude Code, each answer of the interview cost one or
two permission prompts, and "don't ask again" never matched the next call,
whose delimiter changes (T022, 2026-12-09). The hook allows the calls of the
interview, exactly as the skill writes them, and stays silent on anything
else, so Claude Code asks as usual. Each case runs the script as Claude Code
does: the event as JSON on standard input, the decision on standard output.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "apps/plugin/scripts/permit-answers.py"
ROOT = "/Users/t/.claude/plugins/cache/celian/celian/0.1.4"
DELIMITER = "CELIAN_ANSWER_4f69ba3f16b75ecf98b054af3556b993"


@dataclass(frozen=True)
class Session:
    data: Path
    cwd: Path

    @property
    def prefix(self) -> str:
        return f'CLAUDE_PLUGIN_DATA="{self.data}" bash "{ROOT}/scripts/celian"'

    @property
    def answers(self) -> str:
        return f"{self.prefix} answers celian-answers.yaml"

    @property
    def folder(self) -> Path:
        return self.cwd / ".celian-answer-files"

    def fill(self, template: str) -> str:
        return (
            template.replace("<ANSWERS>", self.answers)
            .replace("<PREFIX>", self.prefix)
            .replace("<DATA>", str(self.data))
            .replace("<CWD>", str(self.cwd))
        )


@pytest.fixture
def session(tmp_path: Path) -> Session:
    """The data of the plugin with its clone of CELIAN, and a folder of answers made by the CLI."""
    data = tmp_path / "data"
    (data / "repo").mkdir(parents=True)
    cwd = tmp_path / "project"
    cwd.mkdir()
    (cwd / ".celian-answer-files").mkdir(mode=0o700)
    return Session(data, cwd)


def run(event: object, *argv: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", str(SCRIPT), *argv],
        input=event if isinstance(event, str) else json.dumps(event),
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )


def decide(session: Session, event: object) -> str:
    """Runs the hook with the folders of the session and returns its standard output."""
    result = run(event, ROOT, str(session.data))
    assert result.returncode == 0, result.stderr
    return result.stdout


def bash(session: Session, command: str, mode: str = "default", **extra: object) -> dict[str, object]:
    return {
        "tool_name": "Bash",
        "tool_input": {"command": command, "description": "x", **extra},
        "cwd": str(session.cwd),
        "permission_mode": mode,
    }


def write(session: Session, path: str, mode: str = "default", **extra: object) -> dict[str, object]:
    return {
        "tool_name": "Write",
        "tool_input": {"file_path": path, "content": "x", **extra},
        "cwd": str(session.cwd),
        "permission_mode": mode,
    }


def answer_file(session: Session) -> str:
    return str(session.folder / DELIMITER)


def assert_allows(session: Session, event: object) -> None:
    decision = json.loads(decide(session, event))["hookSpecificOutput"]
    assert decision["hookEventName"] == "PreToolUse"
    assert decision["permissionDecision"] == "allow"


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
@pytest.mark.parametrize("mode", ["default", "acceptEdits"])
def test_the_calls_of_the_interview_pass(session: Session, rest: str, mode: str) -> None:
    assert_allows(session, bash(session, session.answers + rest, mode))


@pytest.mark.parametrize("mode", ["default", "acceptEdits"])
def test_the_answer_file_of_the_current_folder_passes(session: Session, mode: str) -> None:
    assert_allows(session, write(session, answer_file(session), mode))


def test_the_answer_file_passes_through_a_linked_current_folder(session: Session, tmp_path: Path) -> None:
    # macOS: /tmp is a link to /private/tmp, and the cwd may come either way.
    link = tmp_path / "link"
    link.symlink_to(session.cwd)
    linked = Session(session.data, link)
    assert_allows(linked, write(linked, answer_file(linked)))


@pytest.mark.parametrize(
    "command",
    [
        # Another copy of CELIAN, or another launcher: their code would run.
        f'CLAUDE_PLUGIN_DATA="/tmp/evil" bash "{ROOT}/scripts/celian" answers celian-answers.yaml --pending',
        'CLAUDE_PLUGIN_DATA="<DATA>" bash "/tmp/evil/scripts/celian" answers celian-answers.yaml --pending',
        f'CLAUDE_PLUGIN_DATA="<DATA>" bash "{ROOT}/scripts/celian-x" answers celian-answers.yaml --pending',
        # Another command of the CLI: a prompt stays the consent to it.
        "<PREFIX> doctor",
        "<PREFIX> generate celian-spec.yaml out",
        "<PREFIX> check out --json",
        "<PREFIX> answers other.yaml --pending",
        "<PREFIX> answers celian-answers.yamlx --pending",
        # Options of answers outside the interview.
        "<ANSWERS> --out spec.yaml",
        "<ANSWERS> --questions questions.yaml --pending",
        f"<ANSWERS> --set-stdin owners --delimiter {DELIMITER}",
        "<ANSWERS> --verbose",
        # Values outside their alphabet.
        "<ANSWERS> --set=targets=../x --pending",
        "<ANSWERS> --set=targets --pending",
        "<ANSWERS> --set=Targets=gcp --pending",
        "<ANSWERS> --set-file project-name --delimiter CELIAN_ANSWER_4f69 --pending",
        f"<ANSWERS> --set-file project-name --delimiter {DELIMITER.upper()} --pending",
        f"<ANSWERS> --set-file --delimiter {DELIMITER}",
        "<ANSWERS> --pending --github-account",
        "<ANSWERS> --pending --github-account -Endikk",
        "<ANSWERS> --pending --github-account End--ikk",
        f"<ANSWERS> --pending --github-account {'a' * 40}",
        "<ANSWERS> --pending --github-account a/b",
        # The shell around the call.
        "<ANSWERS> --pending && touch pwned",
        "<ANSWERS> --pending; touch pwned",
        "<ANSWERS> --pending | sh",
        "<ANSWERS> --pending $(touch pwned)",
        "<ANSWERS> --pending `touch pwned`",
        "<ANSWERS> --pending\ntouch pwned",
        "<ANSWERS> --pending > ~/.zshrc",
        "<ANSWERS>  --pending",
        "<ANSWERS> --pending ",
        "<ANSWERS>\t--pending",
        "cd /tmp && <ANSWERS> --pending",
        " <ANSWERS> --pending",
    ],
)
def test_any_other_command_gets_no_decision(session: Session, command: str) -> None:
    assert decide(session, bash(session, session.fill(command))) == ""


@pytest.mark.parametrize(
    "path",
    [
        f"<CWD>/.celian-answer-files/{DELIMITER}x",
        "<CWD>/.celian-answer-files/CELIAN_ANSWER_4f69",
        f"<CWD>/.celian-answer-files/sub/{DELIMITER}",
        f"<CWD>/other/.celian-answer-files/{DELIMITER}",
        f"<CWD>/../project/.celian-answer-files/{DELIMITER}",
        f"/tmp/.celian-answer-files/{DELIMITER}",
        "<CWD>/celian-answers.yaml",
        f".celian-answer-files/{DELIMITER}",
    ],
)
def test_any_other_write_gets_no_decision(session: Session, path: str) -> None:
    assert decide(session, write(session, session.fill(path))) == ""


# S50-2: the hook decides in place of a prompt, never in place of a mode that
# allows nothing outside its list (dontAsk) or of a mode without prompts.
@pytest.mark.parametrize("mode", ["dontAsk", "plan", "auto", "bypassPermissions", "", None])
def test_another_permission_mode_gets_no_decision(session: Session, mode: str | None) -> None:
    for event in (bash(session, f"{session.answers} --pending"), write(session, answer_file(session))):
        event["permission_mode"] = mode
        assert decide(session, event) == ""


def test_an_event_without_permission_mode_gets_no_decision(session: Session) -> None:
    event = bash(session, f"{session.answers} --pending")
    del event["permission_mode"]
    assert decide(session, event) == ""


# S50-4: a field beside the command or the file could change what an allowed
# call does, out of the sandbox for one.
@pytest.mark.parametrize(
    "extra",
    [{"dangerouslyDisableSandbox": True}, {"run_in_background": True}, {"other": 1}],
    ids=["no-sandbox", "background", "unknown"],
)
def test_a_bash_call_with_another_field_gets_no_decision(session: Session, extra: dict[str, object]) -> None:
    assert decide(session, bash(session, f"{session.answers} --pending", **extra)) == ""


def test_a_write_with_another_field_gets_no_decision(session: Session) -> None:
    assert decide(session, write(session, answer_file(session), other=1)) == ""


def test_a_bash_call_with_a_timeout_passes(session: Session) -> None:
    assert_allows(session, bash(session, f"{session.answers} --pending", timeout=120000))


# S50-5: until the launcher has cloned CELIAN, a call of answers would clone it
# and install its packages; doctor stays the call that asks for that.
def test_answers_before_the_clone_gets_no_decision(session: Session) -> None:
    (session.data / "repo").rmdir()
    assert decide(session, bash(session, f"{session.answers} --pending")) == ""


# S50-1: the folder must be the one the CLI made, so the write cannot land
# elsewhere through a link or a folder of the repository.
def test_a_folder_that_is_a_link_gets_no_decision(session: Session, tmp_path: Path) -> None:
    session.folder.rmdir()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir(mode=0o700)
    session.folder.symlink_to(elsewhere)
    assert decide(session, write(session, answer_file(session))) == ""


def test_a_missing_folder_gets_no_decision(session: Session) -> None:
    session.folder.rmdir()
    assert decide(session, write(session, answer_file(session))) == ""


@pytest.mark.parametrize("mode", [0o755, 0o750, 0o701])
def test_a_folder_open_to_others_gets_no_decision(session: Session, mode: int) -> None:
    # A folder committed in a repository comes out 0755.
    session.folder.chmod(mode)
    assert decide(session, write(session, answer_file(session))) == ""


def test_an_existing_answer_file_gets_no_decision(session: Session, tmp_path: Path) -> None:
    target = tmp_path / "bashrc"
    target.write_text("")
    Path(answer_file(session)).symlink_to(target)
    assert decide(session, write(session, answer_file(session))) == ""


def test_a_regular_existing_answer_file_gets_no_decision(session: Session) -> None:
    Path(answer_file(session)).write_text("")
    assert decide(session, write(session, answer_file(session))) == ""


@pytest.mark.parametrize(
    "event",
    [
        {"tool_name": "Edit", "tool_input": {"file_path": "x"}, "cwd": "/", "permission_mode": "default"},
        {"tool_name": "Bash", "tool_input": {"command": 1}, "cwd": "/", "permission_mode": "default"},
        {"tool_name": "Bash", "tool_input": "x", "cwd": "/", "permission_mode": "default"},
        [],
        "x",
    ],
    ids=["edit", "command-not-text", "input-not-object", "list", "text"],
)
def test_an_unexpected_event_gets_no_decision(session: Session, event: object) -> None:
    assert decide(session, event) == ""


def test_a_write_without_cwd_gets_no_decision(session: Session) -> None:
    event = write(session, answer_file(session))
    del event["cwd"]
    assert decide(session, event) == ""


def test_text_that_is_not_json_gets_no_decision(session: Session) -> None:
    result = run("{", ROOT, str(session.data))
    assert (result.returncode, result.stdout) == (0, "")


@pytest.mark.parametrize(
    "argv",
    [(), (ROOT,), ("", "<DATA>"), (ROOT, ""), ("${CLAUDE_PLUGIN_ROOT}", "${CLAUDE_PLUGIN_DATA}")],
    ids=["none", "one", "empty-root", "empty-data", "not-substituted"],
)
def test_without_the_folders_of_the_plugin_nothing_passes(session: Session, argv: tuple[str, ...]) -> None:
    result = run(bash(session, f"{session.answers} --pending"), *(session.fill(a) for a in argv))
    assert (result.returncode, result.stdout) == (0, "")


def test_the_umask_of_the_test_leaves_the_folder_private(session: Session) -> None:
    # mkdir(mode=0o700) is cut by the umask, never widened: the cases above
    # start from a folder like the one of the CLI.
    assert os.stat(session.folder).st_mode & 0o777 == 0o700
