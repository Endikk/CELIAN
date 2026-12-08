"""The delimiter of the here-document, drawn by `celian answers --pending` (spec 004, S37-9).

S37-1 moved every free answer to standard input, through a here-document with
the fixed delimiter `CELIAN_ANSWER`. That delimiter was public: an answer that
held a line `CELIAN_ANSWER` closed the here-document there, and the shell ran
the next lines before the CLI saw anything, whenever the agent skipped its
count of lines. [SECU] made a `touch` run that way on the zsh of the machine.

Now `--pending` prints a JSON object: `delimiter`, drawn at random at each call
by the `secrets` module, and `questions`, the list it printed before. The CLI
keeps the delimiter in the answers file. `--set-stdin ID` asks for
`--delimiter`, equal to the last one drawn; the skill writes the same word
after `<<` and on the closing line. So an answer cannot close the
here-document early, since nobody knows the word before the CLI draws it, and
an agent that forgets the rule ends on a refusal of the CLI, not in the shell:

- without `--delimiter`, or with another one, `--set-stdin` exits 2;
- a delimiter serves once: `--set-stdin` uses it up, and a `--pending` in the
  same call draws the next;
- an answer that holds the delimiter exits 2 and spends it: the next answer
  waits for a new `--pending` (S39-3);
- any other refused call writes nothing, so the delimiter stays good for the
  retry.

A here-document whose word is quoted is not expanded: "If any part of word is
quoted, [...] the lines in the here-document are not expanded"
(<https://www.gnu.org/software/bash/manual/html_node/Redirections.html>, read
on 2026-12-07), and for zsh "If any character of word is quoted with single or
double quotes or a '\\', no interpretation is placed upon the characters of the
document" (<https://zsh.sourceforge.io/Doc/Release/Redirection.html>, zsh
5.9.2, read on 2026-12-07). Claude Code runs the Bash tool in the shell of the
user, zsh on a Mac set by default (`CLAUDE_CODE_SHELL`,
<https://code.claude.com/docs/en/env-vars>, read on 2026-12-07 by [SECU]):
the here-document is played by both. The ubuntu-latest runner has no zsh
(image 20261129.29.1, <https://raw.githubusercontent.com/actions/runner-images/main/images/ubuntu/Ubuntu2404-Readme.md>,
read on 2026-12-07), so the zsh case skips there.
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from answers_testing import (
    REPO,
    answers_file,
    delimiter,
    pending_document,
    read_yaml,
    run,
)

DELIMITER = re.compile(r"CELIAN_ANSWER_[0-9a-f]{32}")
OLD_DELIMITER = "CELIAN_ANSWER"
SHELL_TIMEOUT_S = 120


def _with_stdin(monkeypatch: pytest.MonkeyPatch, data: bytes) -> None:
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data), encoding="utf-8"))


def _trap(marker: Path) -> str:
    """A description that would create `marker` if a shell, run in its folder, expanded it.

    The name alone, not the path: a temporary path would carry the description
    past the 200 characters of its field (S39-1).
    """
    return f"Suivi $(touch {marker.name}) `touch {marker.name}` \"l'atelier\" ${{HOME}} \\ et 50 % ; fin"


# The JSON object of --pending.


def test_pending_prints_a_delimiter_and_the_list_of_questions(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    document = pending_document(capsys, answers_file(tmp_path / "notes"))

    assert DELIMITER.fullmatch(document["delimiter"]), document["delimiter"]
    assert isinstance(document["questions"], list)
    assert document["questions"][0]["id"] == "targets"


def test_each_pending_draws_a_new_delimiter(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")

    drawn = {delimiter(capsys, answers) for _ in range(3)}

    assert len(drawn) == 3


def test_the_delimiter_comes_from_the_secrets_module(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import secrets

    asked: list[int | None] = []

    def token_hex(nbytes: int | None = None) -> str:
        asked.append(nbytes)
        return "ab" * 16

    monkeypatch.setattr(secrets, "token_hex", token_hex)

    drawn = delimiter(capsys, answers_file(tmp_path / "notes"))

    assert drawn == "CELIAN_ANSWER_" + "ab" * 16
    assert asked == [16]


def test_the_delimiter_is_kept_in_the_answers_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")

    drawn = delimiter(capsys, answers)

    assert read_yaml(answers)["delimiter"] == drawn
    assert read_yaml(answers)["answers"] == {}


# --set-stdin and --delimiter.


def test_set_stdin_with_the_last_delimiter_writes_the_answer_and_draws_the_next(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    drawn = delimiter(capsys, answers)
    _with_stdin(monkeypatch, b"Suivi des stocks.\n")

    result = run(
        capsys,
        str(answers),
        "--set-stdin",
        "project-description",
        "--delimiter",
        drawn,
        "--pending",
    )

    assert result.code == 0, result.err
    assert read_yaml(answers)["answers"] == {"project-description": "Suivi des stocks."}
    following = json.loads(result.out)["delimiter"]
    assert DELIMITER.fullmatch(following) and following != drawn


@pytest.mark.parametrize(
    "given",
    [None, OLD_DELIMITER, "CELIAN_ANSWER_" + "0" * 32, "", "celian_answer_" + "a" * 32],
)
def test_set_stdin_without_the_last_delimiter_is_refused_and_writes_nothing(
    given: str | None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    answers = answers_file(tmp_path / "notes")
    delimiter(capsys, answers)
    before = answers.read_bytes()
    _with_stdin(monkeypatch, b"Suivi des stocks.\n")
    extra = () if given is None else ("--delimiter", given)

    result = run(capsys, str(answers), "--set-stdin", "project-description", *extra, "--pending")

    assert result.code == 2
    assert "--delimiter" in result.err
    assert result.out == ""
    assert answers.read_bytes() == before


def test_set_stdin_before_any_pending_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    _with_stdin(monkeypatch, b"Suivi des stocks.\n")

    result = run(
        capsys,
        str(answers),
        "--set-stdin",
        "project-description",
        "--delimiter",
        "CELIAN_ANSWER_" + "ab" * 16,
    )

    assert result.code == 2
    assert "--pending" in result.err
    assert not answers.exists()


def test_a_delimiter_serves_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    drawn = delimiter(capsys, answers)
    _with_stdin(monkeypatch, b"Suivi des stocks.\n")
    first = run(capsys, str(answers), "--set-stdin", "project-description", "--delimiter", drawn)
    _with_stdin(monkeypatch, b"Autre chose.\n")

    again = run(capsys, str(answers), "--set-stdin", "project-description", "--delimiter", drawn)

    assert first.code == 0, first.err
    assert again.code == 2
    assert read_yaml(answers)["answers"] == {"project-description": "Suivi des stocks."}


def test_a_refused_answer_keeps_the_delimiter_for_the_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    drawn = delimiter(capsys, answers)
    _with_stdin(monkeypatch, b"une\ndeux\n")
    refused = run(capsys, str(answers), "--set-stdin", "project-description", "--delimiter", drawn)
    _with_stdin(monkeypatch, b"une seule ligne\n")

    retried = run(capsys, str(answers), "--set-stdin", "project-description", "--delimiter", drawn)

    assert refused.code == 2
    assert retried.code == 0, retried.err
    assert read_yaml(answers)["answers"] == {"project-description": "une seule ligne"}


def test_an_answer_that_holds_the_delimiter_is_refused_and_spends_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The delimiter is out once an answer shows it: it never serves again (S39-3)."""
    answers = answers_file(tmp_path / "notes")
    drawn = delimiter(capsys, answers)
    _with_stdin(monkeypatch, f"avant {drawn} après\n".encode())
    refused = run(capsys, str(answers), "--set-stdin", "project-description", "--delimiter", drawn)
    _with_stdin(monkeypatch, b"Suivi des stocks.\n")

    again = run(capsys, str(answers), "--set-stdin", "project-description", "--delimiter", drawn)

    assert refused.code == 2
    assert "delimiter" in refused.err
    assert "--pending" in refused.err
    assert drawn not in refused.err
    stored = read_yaml(answers)
    assert "delimiter" not in stored
    assert stored["answers"] == {}
    assert again.code == 2
    assert read_yaml(answers)["answers"] == {}


def test_delimiter_without_set_stdin_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    drawn = delimiter(capsys, answers)

    result = run(capsys, str(answers), "--set", "targets=local", "--delimiter", drawn)

    assert result.code == 2
    assert read_yaml(answers)["answers"] == {}


# The here-document run by a real shell, in the exact shape of the skill.


def _shell(name: str) -> list[str]:
    found = shutil.which(name)
    if found is None:
        if name == "zsh":
            pytest.skip("zsh is not on the PATH (ubuntu-latest has none)")
        pytest.fail(f"{name} is not on the PATH")
    # zsh -f: no startup file, so no option of the machine changes the test.
    return [found, "-f", "-c"] if name == "zsh" else [found, "-c"]


def _skill_command(drawn: str, lines: list[str]) -> str:
    """The command the skill writes, the answer lines inside, the delimiter literal."""
    body = "".join(f"{line}\n" for line in lines)
    return (
        '"$CELIAN_PYTHON" -m celian answers "$CELIAN_ANSWERS" --set-stdin project-description'
        f" --delimiter {drawn} --pending <<'{drawn}'\n{body}{drawn}\n"
    )


def _run_shell(
    shell: list[str], script: str, tmp_path: Path, answers: Path
) -> subprocess.CompletedProcess[str]:
    environment = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(tmp_path),
        "PYTHONPATH": str(REPO / "apps" / "cli" / "src"),
        "CELIAN_PYTHON": sys.executable,
        "CELIAN_ANSWERS": str(answers),
    }
    return subprocess.run(
        [*shell, script],
        env=environment,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        timeout=SHELL_TIMEOUT_S,
    )


@pytest.mark.parametrize("shell_name", ["bash", "zsh"])
def test_the_here_document_of_the_skill_brings_the_answer_unchanged(
    shell_name: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    shell = _shell(shell_name)
    answers = answers_file(tmp_path / "notes")
    marker = tmp_path / "ran"
    value = _trap(marker)
    drawn = delimiter(capsys, answers)

    done = _run_shell(shell, _skill_command(drawn, [value]), tmp_path, answers)

    assert done.returncode == 0, done.stderr
    assert read_yaml(answers)["answers"] == {"project-description": value}
    assert not marker.exists()


@pytest.mark.parametrize("shell_name", ["bash", "zsh"])
def test_a_line_equal_to_a_guessed_delimiter_never_closes_the_here_document(
    shell_name: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The proof of [SECU] replayed: a touch after a delimiter line never runs."""
    shell = _shell(shell_name)
    answers = answers_file(tmp_path / "notes")
    markers = [tmp_path / "ran-old", tmp_path / "ran-guess", tmp_path / "ran-prefix"]
    drawn = delimiter(capsys, answers)
    before = answers.read_bytes()
    lines = [
        "Suivi des stocks.",
        OLD_DELIMITER,
        f"touch {markers[0]}",
        "CELIAN_ANSWER_" + "0" * 32,
        f"touch {markers[1]}",
        "CELIAN_ANSWER_",
        f"touch {markers[2]}",
    ]

    done = _run_shell(shell, _skill_command(drawn, lines), tmp_path, answers)

    assert done.returncode == 2, (done.stdout, done.stderr)
    assert "one line" in done.stderr
    assert [marker.name for marker in markers if marker.exists()] == []
    assert answers.read_bytes() == before
