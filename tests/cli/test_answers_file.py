"""`celian answers --set-file ID=PATH`: a free answer read from a file, never through the shell (spec 004, S39-2).

Since S37-1 the skill `start` passed each text or list answer on standard
input, through a here-document. Only its quotes kept the shell from expanding
`$(...)` and backquotes in the text, and only the instruction to the agent
kept the quotes there (S39-2). Decision of the DSI of 2026-12-07: the text of
the tech lead no longer goes through the shell. The agent writes it with the
Write tool of Claude Code, in a file of a folder at mode 0700 under
`${CLAUDE_PLUGIN_DATA}` that the launcher makes, and the command line carries
the id, the delimiter and the path, nothing else.

The CLI reads that file itself:

- the path is absolute, and the name of the file is the delimiter that the
  last `--pending` drew, so each answer has a new file, bound to the question
  asked, and the delimiter keeps its rules (S37-9): given by `--delimiter`,
  the last one drawn, used once;
- the folder of the file is a folder, not a link, owned by the user and
  closed to others (mode 0700): the current folder of the session, which a
  cloned repository can fill with links, is refused;
- the file is opened with O_NOFOLLOW, so a link in its place is refused and
  never followed; it must be a regular file, 4096 bytes at most, UTF-8 text;
- the file is removed once read, whatever the answer gives: a refused answer
  is written again in a file of the same name, and nothing stays behind. A
  file the CLI does not read (wrong delimiter, wrong folder) is left as it is.

An empty file is the empty answer. The rules of the answer itself are those
of `--set-stdin`: one line, the form of its field (S39-1).
"""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import pytest
from answers_testing import Run, answers_file, delimiter, read_yaml, run

FOLDER_MODE = 0o700


def _answer_folder(base: Path) -> Path:
    """The folder that the launcher makes under CLAUDE_PLUGIN_DATA, at mode 0700."""
    folder = base / "plugin-data" / "answers"
    folder.mkdir(parents=True)
    folder.chmod(FOLDER_MODE)
    return folder


def _set_file(
    capsys: pytest.CaptureFixture[str], answers: Path, question: str, path: Path, drawn: str
) -> Run:
    return run(capsys, str(answers), "--set-file", f"{question}={path}", "--delimiter", drawn)


def _trap(marker: Path) -> str:
    """A description that would create `marker` if a shell, run in its folder, expanded it."""
    return f"Suivi $(touch {marker.name}) `touch {marker.name}` \"l'atelier\" ${{HOME}} \\ fin"


def test_a_text_read_from_its_file_is_written_as_typed_and_the_file_removed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    answers = answers_file(tmp_path / "notes")
    folder = _answer_folder(tmp_path)
    marker = tmp_path / "ran"
    value = _trap(marker)
    drawn = delimiter(capsys, answers)
    (folder / drawn).write_text(value, encoding="utf-8")

    result = _set_file(capsys, answers, "project-description", folder / drawn, drawn)

    assert result.code == 0, result.err
    assert read_yaml(answers)["answers"] == {"project-description": value}
    assert not (folder / drawn).exists()
    assert not marker.exists()


def test_a_list_read_from_its_file_takes_values_separated_by_commas(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    folder = _answer_folder(tmp_path)
    drawn = delimiter(capsys, answers)
    (folder / drawn).write_bytes(b"@octo, @acme/core\n")

    result = _set_file(capsys, answers, "owners", folder / drawn, drawn)

    assert result.code == 0, result.err
    assert read_yaml(answers)["answers"] == {"owners": ["@octo", "@acme/core"]}


def test_an_empty_file_is_the_empty_answer(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    folder = _answer_folder(tmp_path)
    drawn = delimiter(capsys, answers)
    (folder / drawn).write_bytes(b"")

    result = _set_file(capsys, answers, "repository", folder / drawn, drawn)

    assert result.code == 0, result.err
    assert read_yaml(answers)["answers"] == {"repository": ""}


def test_the_set_file_and_pending_of_one_call_draw_the_next_delimiter(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    folder = _answer_folder(tmp_path)
    drawn = delimiter(capsys, answers)
    (folder / drawn).write_bytes(b"Suivi des stocks.\n")

    result = run(
        capsys,
        str(answers),
        "--set-file",
        f"project-description={folder / drawn}",
        "--delimiter",
        drawn,
        "--pending",
    )

    assert result.code == 0, result.err
    assert read_yaml(answers)["delimiter"] not in (None, drawn)


def test_a_refused_answer_removes_its_file_and_keeps_the_delimiter(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    folder = _answer_folder(tmp_path)
    drawn = delimiter(capsys, answers)
    (folder / drawn).write_bytes(b"une\ndeux\n")
    refused = _set_file(capsys, answers, "project-description", folder / drawn, drawn)
    removed = not (folder / drawn).exists()
    (folder / drawn).write_bytes(b"une seule ligne\n")

    retried = _set_file(capsys, answers, "project-description", folder / drawn, drawn)

    assert refused.code == 2
    assert "one line" in refused.err
    assert removed
    assert retried.code == 0, retried.err
    assert read_yaml(answers)["answers"] == {"project-description": "une seule ligne"}


def test_a_delimiter_serves_once_by_set_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    folder = _answer_folder(tmp_path)
    drawn = delimiter(capsys, answers)
    (folder / drawn).write_bytes(b"Suivi des stocks.\n")
    first = _set_file(capsys, answers, "project-description", folder / drawn, drawn)
    (folder / drawn).write_bytes(b"Autre chose.\n")

    again = _set_file(capsys, answers, "project-description", folder / drawn, drawn)

    assert first.code == 0, first.err
    assert again.code == 2
    assert read_yaml(answers)["answers"] == {"project-description": "Suivi des stocks."}
    assert (folder / drawn).exists()


def test_an_answer_that_holds_the_delimiter_spends_it_and_removes_its_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The delimiter is out once an answer shows it: a new --pending draws the next (S39-3)."""
    answers = answers_file(tmp_path / "notes")
    folder = _answer_folder(tmp_path)
    drawn = delimiter(capsys, answers)
    (folder / drawn).write_bytes(f"avant {drawn} après\n".encode())
    refused = _set_file(capsys, answers, "project-description", folder / drawn, drawn)
    removed = not (folder / drawn).exists()
    (folder / drawn).write_bytes(b"Suivi des stocks.\n")

    again = _set_file(capsys, answers, "project-description", folder / drawn, drawn)
    following = delimiter(capsys, answers)
    (folder / following).write_bytes(b"Suivi des stocks.\n")
    retried = _set_file(capsys, answers, "project-description", folder / following, following)

    assert refused.code == 2
    assert "--pending" in refused.err
    assert drawn not in refused.err
    assert removed
    assert again.code == 2
    assert retried.code == 0, retried.err
    assert read_yaml(answers)["answers"] == {"project-description": "Suivi des stocks."}


# Refusals before the file is read: it stays as it is, and nothing is written.


def _refused_unread(result: Run, answers: Path, before: bytes, path: Path, content: bytes) -> None:
    assert result.code == 2
    assert result.out == ""
    assert answers.read_bytes() == before
    if not path.is_symlink():
        assert path.read_bytes() == content


def test_a_file_not_named_after_the_delimiter_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    folder = _answer_folder(tmp_path)
    drawn = delimiter(capsys, answers)
    before = answers.read_bytes()
    path = folder / "answer.txt"
    path.write_bytes(b"Suivi des stocks.\n")

    result = _set_file(capsys, answers, "project-description", path, drawn)

    _refused_unread(result, answers, before, path, b"Suivi des stocks.\n")
    assert "delimiter" in result.err


def test_a_relative_path_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    folder = _answer_folder(tmp_path)
    drawn = delimiter(capsys, answers)
    before = answers.read_bytes()
    (folder / drawn).write_bytes(b"Suivi des stocks.\n")
    monkeypatch.chdir(folder)

    result = _set_file(capsys, answers, "project-description", Path(drawn), drawn)

    _refused_unread(result, answers, before, folder / drawn, b"Suivi des stocks.\n")


@pytest.mark.parametrize("mode", [0o755, 0o750, 0o701])
def test_a_folder_open_to_others_is_refused(
    mode: int, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    folder = _answer_folder(tmp_path)
    folder.chmod(mode)
    drawn = delimiter(capsys, answers)
    before = answers.read_bytes()
    (folder / drawn).write_bytes(b"Suivi des stocks.\n")

    result = _set_file(capsys, answers, "project-description", folder / drawn, drawn)

    _refused_unread(result, answers, before, folder / drawn, b"Suivi des stocks.\n")
    assert "0700" in result.err


def test_a_folder_that_is_a_link_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    folder = _answer_folder(tmp_path)
    link = tmp_path / "linked-answers"
    link.symlink_to(folder, target_is_directory=True)
    drawn = delimiter(capsys, answers)
    before = answers.read_bytes()
    (folder / drawn).write_bytes(b"Suivi des stocks.\n")

    result = _set_file(capsys, answers, "project-description", link / drawn, drawn)

    _refused_unread(result, answers, before, folder / drawn, b"Suivi des stocks.\n")


def test_a_file_that_is_a_link_is_refused_and_never_followed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    folder = _answer_folder(tmp_path)
    target = tmp_path / "elsewhere.txt"
    target.write_bytes(b"Texte d'un autre fichier du compte.\n")
    drawn = delimiter(capsys, answers)
    before = answers.read_bytes()
    (folder / drawn).symlink_to(target)

    result = _set_file(capsys, answers, "project-description", folder / drawn, drawn)

    _refused_unread(result, answers, before, folder / drawn, b"")
    assert target.read_bytes() == b"Texte d'un autre fichier du compte.\n"
    assert "Texte" not in result.err


def test_a_file_that_is_not_regular_is_refused_without_waiting(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    folder = _answer_folder(tmp_path)
    drawn = delimiter(capsys, answers)
    before = answers.read_bytes()
    os.mkfifo(folder / drawn)

    result = _set_file(capsys, answers, "project-description", folder / drawn, drawn)

    assert result.code == 2
    assert answers.read_bytes() == before


def test_a_missing_file_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    answers = answers_file(tmp_path / "notes")
    folder = _answer_folder(tmp_path)
    drawn = delimiter(capsys, answers)
    before = answers.read_bytes()

    result = _set_file(capsys, answers, "project-description", folder / drawn, drawn)

    assert result.code == 2
    assert answers.read_bytes() == before


@pytest.mark.parametrize(
    "content", [b"x" * 4097, b"premi\xe8re ligne\n"], ids=["over-4096-bytes", "not-utf-8"]
)
def test_a_file_too_long_or_not_utf8_is_refused_and_removed(
    content: bytes, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    folder = _answer_folder(tmp_path)
    drawn = delimiter(capsys, answers)
    before = answers.read_bytes()
    (folder / drawn).write_bytes(content)

    result = _set_file(capsys, answers, "project-description", folder / drawn, drawn)

    assert result.code == 2
    assert answers.read_bytes() == before
    assert not (folder / drawn).exists()


# The delimiter and the other options.


@pytest.mark.parametrize("given", [None, "CELIAN_ANSWER_" + "0" * 32])
def test_set_file_without_the_last_delimiter_is_refused_and_leaves_the_file(
    given: str | None, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    folder = _answer_folder(tmp_path)
    drawn = delimiter(capsys, answers)
    before = answers.read_bytes()
    (folder / drawn).write_bytes(b"Suivi des stocks.\n")
    extra = [] if given is None else ["--delimiter", given]

    result = run(
        capsys, str(answers), "--set-file", f"project-description={folder / drawn}", *extra
    )

    _refused_unread(result, answers, before, folder / drawn, b"Suivi des stocks.\n")


@pytest.mark.parametrize(
    "arguments",
    [
        pytest.param(["--set-file", "project-name={path}", "--set-file", "owners={path}"], id="twice"),
        pytest.param(["--set-file", "project-name={path}", "--set-stdin", "owners"], id="with-stdin"),
        pytest.param(["--set", "project-name=demo", "--set-file", "project-name={path}"], id="with-set"),
        pytest.param(["--set-file", "{path}"], id="no-equals"),
    ],
)
def test_set_file_is_refused_with_another_free_answer_or_without_an_id(
    arguments: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    answers = answers_file(tmp_path / "notes")
    folder = _answer_folder(tmp_path)
    drawn = delimiter(capsys, answers)
    before = answers.read_bytes()
    path = folder / drawn
    path.write_bytes(b"demo\n")
    filled = [one.replace("{path}", str(path)) for one in arguments]
    # Standard input for the case with --set-stdin: the refusal must not depend on it.
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"demo\n"), encoding="utf-8"))

    result = run(capsys, str(answers), *filled, "--delimiter", drawn)

    _refused_unread(result, answers, before, path, b"demo\n")
