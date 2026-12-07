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

Since S37-9, `--set-stdin` also takes `--delimiter`, the delimiter that the
last `--pending` drew: test_answers_delimiter.py holds those rules and the
here-document run by a real shell.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest
from answers_testing import Run, answers_file, delimiter, read_yaml, run


def _with_stdin(monkeypatch: pytest.MonkeyPatch, data: bytes) -> None:
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data), encoding="utf-8"))


def _trap(marker: Path) -> str:
    """A description that would create `marker` if a shell, run in its folder, expanded it.

    The name alone, not the path: a temporary path would carry the description
    past the 200 characters of its field (S39-1).
    """
    return f"Suivi $(touch {marker.name}) `touch {marker.name}` \"l'atelier\" ${{HOME}} \\ et 50 % ; fin"


def _set_stdin(capsys: pytest.CaptureFixture[str], answers: Path, *args: str) -> Run:
    """`answers <file> ARGS --delimiter D`, D printed by a `--pending` run just before."""
    drawn = delimiter(capsys, answers)
    return run(capsys, str(answers), *args, "--delimiter", drawn)


def _snapshot(path: Path) -> bytes:
    return path.read_bytes()


def test_a_text_read_on_stdin_is_written_as_typed_and_runs_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    marker = tmp_path / "ran"
    value = _trap(marker)
    _with_stdin(monkeypatch, f"{value}\n".encode())

    result = _set_stdin(capsys, answers, "--set-stdin", "project-description")

    assert result.code == 0, result.err
    assert read_yaml(answers)["answers"] == {"project-description": value}
    assert not marker.exists()


def test_a_list_read_on_stdin_takes_values_separated_by_commas(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    _with_stdin(monkeypatch, b"@octo, @acme/core\n")

    result = _set_stdin(capsys, answers, "--set-stdin", "owners")

    assert result.code == 0, result.err
    assert read_yaml(answers)["answers"] == {"owners": ["@octo", "@acme/core"]}


@pytest.mark.parametrize("data", [b"premi\xc3\xa8re ligne\nseconde ligne\n", b"une\rdeux\n"])
def test_an_answer_on_several_lines_is_refused_and_nothing_is_written(
    data: bytes,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    answers = answers_file(tmp_path / "notes")
    drawn = delimiter(capsys, answers)
    before = _snapshot(answers)
    _with_stdin(monkeypatch, data)

    result = run(
        capsys,
        str(answers),
        "--set-stdin",
        "project-description",
        "--delimiter",
        drawn,
        "--pending",
    )

    assert result.code == 2
    assert "one line" in result.err
    assert result.out == ""
    assert _snapshot(answers) == before


def test_a_line_break_given_to_set_is_refused_too(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`--set` takes a choice only (S40-6): the line break comes in a choice here."""
    answers = answers_file(tmp_path / "notes")

    result = run(capsys, str(answers), "--set", "targets=local\ndeux")

    assert result.code == 2
    assert "one line" in result.err
    assert not answers.exists()


def test_set_stdin_and_set_on_the_same_question_are_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    _with_stdin(monkeypatch, b"local\n")

    result = _set_stdin(capsys, answers, "--set", "targets=gcp", "--set-stdin", "targets")

    assert result.code == 2
    assert "targets is answered by --set and by a free answer" in result.err
    assert read_yaml(answers)["answers"] == {}


def test_set_stdin_given_twice_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    _with_stdin(monkeypatch, b"notes\n")

    result = _set_stdin(
        capsys, answers, "--set-stdin", "project-name", "--set-stdin", "project-description"
    )

    assert result.code == 2
    assert "--set-stdin" in result.err
    assert read_yaml(answers)["answers"] == {}


def test_set_applies_before_set_stdin_on_another_question(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    _with_stdin(monkeypatch, b"Suivi des stocks.\n")

    result = _set_stdin(
        capsys, answers, "--set", "targets=local", "--set-stdin", "project-description"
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

    result = _set_stdin(capsys, answers, "--set-stdin", "targets")

    assert result.code == 2
    assert read_yaml(answers)["answers"] == {}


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

    result = _set_stdin(capsys, answers, "--set-stdin", "project-description")

    assert result.code == 2
    assert why in result.err
    assert read_yaml(answers)["answers"] == {}


# S37-11: an empty standard input is no answer. A here-document ends each of
# its lines, so one empty line is the empty answer given on purpose; no byte
# at all means that no here-document came, or that it closed early.


def test_an_empty_standard_input_is_refused_and_nothing_is_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    drawn = delimiter(capsys, answers)
    before = _snapshot(answers)
    _with_stdin(monkeypatch, b"")

    result = run(
        capsys,
        str(answers),
        "--set-stdin",
        "project-description",
        "--delimiter",
        drawn,
        "--pending",
    )

    assert result.code == 2
    assert "empty" in result.err
    assert result.out == ""
    assert _snapshot(answers) == before


def test_a_closed_standard_input_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    drawn = delimiter(capsys, answers)
    before = _snapshot(answers)
    # Python sets sys.stdin to None when the process starts with no descriptor 0.
    monkeypatch.setattr(sys, "stdin", None)

    result = run(
        capsys, str(answers), "--set-stdin", "project-description", "--delimiter", drawn
    )

    assert result.code == 2
    assert "empty" in result.err
    assert _snapshot(answers) == before


def test_one_empty_line_is_the_empty_answer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    _with_stdin(monkeypatch, b"\n")

    result = _set_stdin(capsys, answers, "--set-stdin", "repository")

    assert result.code == 0, result.err
    assert read_yaml(answers)["answers"] == {"repository": ""}
