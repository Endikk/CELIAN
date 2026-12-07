"""`celian answers --set-stdin ID`: a free answer read on standard input (spec 004, S37-1).

The skill `start` used to write each answer as `--set=<id>=<value>` in a line
of Bash. A free text holding `$(...)`, a backquote or a quote ran or broke the
command before the CLI could check it: inside double quotes, Bash keeps `$`,
the backquote and the backslash active
(<https://www.gnu.org/software/bash/manual/html_node/Double-Quotes.html>, read
on 2026-12-07). A text or a list answer now comes on standard input, through
a here-document whose delimiter is quoted, and "the lines in the here-document
are not expanded"
(<https://www.gnu.org/software/bash/manual/html_node/Redirections.html>, read
on 2026-12-07). A choice keeps `--set`: its value is closed, and the CLI
refuses one outside the list before it writes or prints anything.

An answer holds one line. No field of the spec that a question fills accepts a
line break (`line200` and the patterns of schema/spec.schema.json), so the CLI
refuses one when the answer comes in, code 2, and the skill asks again at once
instead of failing at `--out` after the whole interview.
"""

from __future__ import annotations

import io
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from answers_testing import REPO, answers_file, read_yaml, run

HERE_DOCUMENT_TIMEOUT_S = 120


def _with_stdin(monkeypatch: pytest.MonkeyPatch, data: bytes) -> None:
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data), encoding="utf-8"))


def _trap(marker: Path) -> str:
    """A description that would create `marker` if a shell ever expanded it."""
    return f"Suivi $(touch {marker}) `touch {marker}` \"l'atelier\" ${{HOME}} \\ et 50 % ; fin"


def test_a_text_read_on_stdin_is_written_as_typed_and_runs_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    marker = tmp_path / "ran"
    value = _trap(marker)
    _with_stdin(monkeypatch, f"{value}\n".encode())

    result = run(capsys, str(answers), "--set-stdin", "project-description")

    assert result.code == 0, result.err
    assert read_yaml(answers)["answers"] == {"project-description": value}
    assert not marker.exists()


def test_a_list_read_on_stdin_takes_values_separated_by_commas(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    _with_stdin(monkeypatch, b"@octo, @acme/core\n")

    result = run(capsys, str(answers), "--set-stdin", "owners")

    assert result.code == 0, result.err
    assert read_yaml(answers)["answers"] == {"owners": ["@octo", "@acme/core"]}


def test_a_quoted_here_document_reaches_the_cli_unchanged(tmp_path: Path) -> None:
    """The exact shape the skill writes, run by a real Bash."""
    bash = shutil.which("bash")
    assert bash is not None, "bash is not on the PATH"
    answers = answers_file(tmp_path / "notes")
    marker = tmp_path / "ran"
    value = _trap(marker)
    script = (
        '"$CELIAN_PYTHON" -m celian answers "$CELIAN_ANSWERS" --set-stdin project-description'
        " <<'CELIAN_ANSWER'\n"
        f"{value}\n"
        "CELIAN_ANSWER\n"
    )
    environment = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(tmp_path),
        "PYTHONPATH": str(REPO / "cli" / "src"),
        "CELIAN_PYTHON": sys.executable,
        "CELIAN_ANSWERS": str(answers),
    }

    done = subprocess.run(
        [bash, "-c", script],
        env=environment,
        capture_output=True,
        text=True,
        check=False,
        timeout=HERE_DOCUMENT_TIMEOUT_S,
    )

    assert done.returncode == 0, done.stderr
    assert read_yaml(answers)["answers"] == {"project-description": value}
    assert not marker.exists()


@pytest.mark.parametrize("data", [b"premi\xc3\xa8re ligne\nseconde ligne\n", b"une\rdeux\n"])
def test_an_answer_on_several_lines_is_refused_and_nothing_is_written(
    data: bytes,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    answers = answers_file(tmp_path / "notes")
    _with_stdin(monkeypatch, data)

    result = run(capsys, str(answers), "--set-stdin", "project-description", "--pending")

    assert result.code == 2
    assert "one line" in result.err
    assert result.out == ""
    assert not answers.exists()


def test_a_line_break_given_to_set_is_refused_too(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")

    result = run(capsys, str(answers), "--set", "project-description=une\ndeux")

    assert result.code == 2
    assert "one line" in result.err
    assert not answers.exists()


def test_set_stdin_and_set_on_the_same_question_are_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    _with_stdin(monkeypatch, b"Suivi des stocks.\n")

    result = run(
        capsys,
        str(answers),
        "--set",
        "project-description=Autre chose.",
        "--set-stdin",
        "project-description",
    )

    assert result.code == 2
    assert "project-description" in result.err
    assert not answers.exists()


def test_set_stdin_given_twice_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    _with_stdin(monkeypatch, b"notes\n")

    result = run(
        capsys, str(answers), "--set-stdin", "project-name", "--set-stdin", "project-description"
    )

    assert result.code == 2
    assert "--set-stdin" in result.err
    assert not answers.exists()


def test_set_applies_before_set_stdin_on_another_question(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    _with_stdin(monkeypatch, b"Suivi des stocks.\n")

    result = run(
        capsys, str(answers), "--set", "targets=local", "--set-stdin", "project-description"
    )

    assert result.code == 0, result.err
    assert read_yaml(answers)["answers"] == {
        "targets": "local",
        "project-description": "Suivi des stocks.",
    }


@pytest.mark.parametrize("value", ["aws", "$(id)", "local; id"])
def test_a_choice_outside_its_list_is_refused_before_anything_is_written_or_printed(
    value: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    spec = tmp_path / "celian-spec.yaml"

    pending = run(capsys, str(answers), "--set", f"targets={value}", "--pending")
    written = run(capsys, str(answers), "--set", f"targets={value}", "--out", str(spec))

    assert (pending.code, written.code) == (2, 2)
    assert pending.out == "" and written.out == ""
    assert not answers.exists()
    assert not spec.exists()


def test_a_choice_read_on_stdin_outside_its_list_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    _with_stdin(monkeypatch, b"aws\n")

    result = run(capsys, str(answers), "--set-stdin", "targets")

    assert result.code == 2
    assert not answers.exists()


@pytest.mark.parametrize(
    ("data", "why"),
    [(b"a" * 4097, "4096 bytes"), (b"\xff\xfe\n", "UTF-8")],
)
def test_stdin_too_long_or_not_utf8_is_refused(
    data: bytes,
    why: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    answers = answers_file(tmp_path / "notes")
    _with_stdin(monkeypatch, data)

    result = run(capsys, str(answers), "--set-stdin", "project-description")

    assert result.code == 2
    assert why in result.err
    assert not answers.exists()
