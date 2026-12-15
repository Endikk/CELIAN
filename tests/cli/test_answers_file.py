"""`celian answers --set-file ID`: a free answer read from a file, never through the shell (spec 004, S39-2, S40-1).

Since S37-1 the skill `start` passed each text or list answer on standard
input, through a here-document. Only its quotes kept the shell from expanding
`$(...)` and backquotes in the text, and only the instruction to the agent
kept the quotes there (S39-2). Decision of the DSI of 2026-12-07: the text of
the tech lead no longer goes through the shell. The agent writes it with the
Write tool of Claude Code in a file, and the command line carries the id and
the delimiter, nothing else.

S40-1, decision of the DSI of 2026-12-07: that file no longer lives under
`~/.claude/`, a protected path of Claude Code, where each write asked the tech
lead and offered to open the whole folder for the session. The CLI keeps it
beside the answers file, in the working folder:

- `--pending` makes the folder `.celian-answer-files` beside the answers file,
  at mode 0700, and prints in its JSON `answer_file`, the absolute path of the
  file to write for the question asked: that folder, then the delimiter it
  draws, so each answer has a new file, bound to the question asked (S37-9);
- a folder found there that is open to others, as Git leaves a folder it
  checks out, is closed again to 0700; a link, an object that is not a folder,
  or a folder of another account is refused, and nothing is written or
  printed;
- `--set-file ID` takes no path: the CLI builds it again from the answers
  file and the delimiter given, so the command line names no file. There the
  folder must already be at mode 0700: a folder opened between the two calls
  is refused, not repaired;
- the file is opened with O_NOFOLLOW, so a link in its place is refused and
  never followed; it must be a regular file, 4096 bytes at most, UTF-8 text;
- the file is removed once read, whatever the answer gives. A file the CLI
  does not read (wrong delimiter, folder refused) is left as it is.

An empty file is the empty answer. The rules of the answer itself are those
of `--set-stdin`: one line, the form of its field (S39-1).
"""

from __future__ import annotations

import io
import os
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from answers_testing import Run, answers_file, pending_document, read_yaml, run

FOLDER = ".celian-answer-files"
FOLDER_MODE = 0o700
# What a refusal says when the CLI did not read the file (S40-4): the answer
# was not judged, so the skill does not ask the tech lead again.
UNREAD = "left unread"
# A name that a delimiter takes, and that --pending removes (S40-4).
LEFT = "CELIAN_ANSWER_" + "0" * 32
# What the CLI writes in the folder when it misses one (S41-4, S47-8): every
# file of it ignored.
IGNORE = ".gitignore"


def _pending(capsys: pytest.CaptureFixture[str], answers: Path) -> dict[str, Any]:
    return pending_document(capsys, answers)


def _write(document: dict[str, Any], content: bytes) -> Path:
    """The answer written where `--pending` said, as the Write tool writes it."""
    path = Path(document["answer_file"])
    path.write_bytes(content)
    return path


def _set_file(
    capsys: pytest.CaptureFixture[str], answers: Path, question: str, drawn: str, *extra: str
) -> Run:
    return run(capsys, str(answers), "--set-file", question, "--delimiter", drawn, *extra)


def _trap(marker: Path) -> str:
    """A description that would create `marker` if a shell, run in its folder, expanded it."""
    return f"Suivi $(touch {marker.name}) `touch {marker.name}` \"l'atelier\" ${{HOME}} \\ fin"


def _mode(path: Path) -> int:
    return stat.S_IMODE(os.lstat(path).st_mode)


# --pending: the folder and the path of the file.


def test_pending_makes_the_folder_beside_the_answers_file_and_prints_the_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")

    document = _pending(capsys, answers)

    folder = answers.parent / FOLDER
    assert folder.is_dir() and not folder.is_symlink()
    assert _mode(folder) == FOLDER_MODE
    assert document["answer_file"] == str(folder / document["delimiter"])
    assert [path.name for path in folder.iterdir()] == [IGNORE]


def test_the_printed_path_is_absolute_when_the_answers_file_is_relative(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    monkeypatch.chdir(answers.parent)

    document = _pending(capsys, Path(answers.name))

    printed = Path(document["answer_file"])
    assert printed.is_absolute()
    assert printed == Path.cwd() / FOLDER / document["delimiter"]


def test_each_pending_prints_a_new_path(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    answers = answers_file(tmp_path / "notes")

    first = _pending(capsys, answers)["answer_file"]
    second = _pending(capsys, answers)["answer_file"]

    assert first != second
    assert Path(first).parent == Path(second).parent


@pytest.mark.parametrize("mode", [0o755, 0o750, 0o777])
def test_pending_closes_an_open_folder_again(
    mode: int, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A folder of a cloned repository comes at the mode of the checkout, never 0700."""
    answers = answers_file(tmp_path / "notes")
    folder = answers.parent / FOLDER
    folder.mkdir()
    folder.chmod(mode)

    result = run(capsys, str(answers), "--pending")

    assert result.code == 0, result.err
    assert _mode(folder) == FOLDER_MODE
    assert (folder / IGNORE).read_bytes() == b"*\n"


def test_git_sees_no_file_of_the_folder_that_pending_makes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """S41-4: a session cut between the write and --set-file leaves the file; `git add -A` skips it."""
    answers = answers_file(tmp_path / "notes")
    subprocess.run(["git", "init", "-q", str(answers.parent)], check=True)
    _write(_pending(capsys, answers), b"Suivi des stocks.\n")

    seen = subprocess.run(
        ["git", "-C", str(answers.parent), "status", "--porcelain", "--untracked-files=all"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout

    assert (answers.parent / FOLDER / IGNORE).read_bytes() == b"*\n"
    assert FOLDER not in seen


def test_pending_gives_its_gitignore_to_a_found_folder_without_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """S47-8: the folder that a plugin 0.1.x made has no .gitignore; the answer left there stays hidden."""
    answers = answers_file(tmp_path / "notes")
    subprocess.run(["git", "init", "-q", str(answers.parent)], check=True)
    folder = answers.parent / FOLDER
    folder.mkdir(mode=FOLDER_MODE)
    _write(_pending(capsys, answers), b"Suivi des stocks.\n")

    seen = subprocess.run(
        ["git", "-C", str(answers.parent), "status", "--porcelain", "--untracked-files=all"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout

    assert (folder / IGNORE).read_bytes() == b"*\n"
    assert _mode(folder / IGNORE) == 0o600
    assert FOLDER not in seen


@pytest.mark.parametrize("target_exists", [True, False], ids=["to-a-file", "dangling"])
def test_pending_never_follows_a_gitignore_that_is_a_link(
    target_exists: bool, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """S47-8: the .gitignore is made without following a link, and a link found there is left as it is."""
    answers = answers_file(tmp_path / "notes")
    folder = answers.parent / FOLDER
    folder.mkdir(mode=FOLDER_MODE)
    target = tmp_path / "elsewhere.txt"
    if target_exists:
        target.write_bytes(b"Texte d'un autre fichier du compte.\n")
    (folder / IGNORE).symlink_to(target)

    result = run(capsys, str(answers), "--pending")

    assert result.code == 0, result.err
    assert (folder / IGNORE).is_symlink()
    if target_exists:
        assert target.read_bytes() == b"Texte d'un autre fichier du compte.\n"
    else:
        assert not os.path.lexists(target)


def _refused_before_anything(result: Run, answers: Path) -> None:
    assert result.code == 2
    assert result.out == ""
    assert not answers.exists()
    # S41-1: the agent reads the refusal, and acceptEdits would run its rm
    # without asking; the message is for the tech lead.
    assert "remove it yourself, or run from another folder" in result.err


def test_pending_refuses_a_folder_that_is_a_link_and_never_follows_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    elsewhere.chmod(0o755)
    (answers.parent / FOLDER).symlink_to(elsewhere, target_is_directory=True)

    result = run(capsys, str(answers), "--pending")

    _refused_before_anything(result, answers)
    assert FOLDER in result.err
    assert _mode(elsewhere) == 0o755
    assert list(elsewhere.iterdir()) == []


def test_pending_refuses_a_folder_that_is_a_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    (answers.parent / FOLDER).write_bytes(b"kept\n")

    result = run(capsys, str(answers), "--pending")

    _refused_before_anything(result, answers)
    assert (answers.parent / FOLDER).read_bytes() == b"kept\n"


def test_pending_refuses_a_folder_of_another_account(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    (answers.parent / FOLDER).mkdir(mode=FOLDER_MODE)
    other = os.getuid() + 1
    monkeypatch.setattr(os, "getuid", lambda: other)

    result = run(capsys, str(answers), "--pending")

    _refused_before_anything(result, answers)
    assert "belong" in result.err


# --set-file ID: the answer read from the file that --pending named.


def test_a_text_read_from_its_file_is_written_as_typed_and_the_file_removed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    answers = answers_file(tmp_path / "notes")
    marker = tmp_path / "ran"
    value = _trap(marker)
    document = _pending(capsys, answers)
    path = _write(document, value.encode())

    result = _set_file(capsys, answers, "project-description", document["delimiter"])

    assert result.code == 0, result.err
    assert read_yaml(answers)["answers"] == {"project-description": value}
    assert not path.exists()
    assert not marker.exists()


def test_a_list_read_from_its_file_takes_values_separated_by_commas(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    _write(document, b"@octo, @acme/core\n")

    result = _set_file(capsys, answers, "owners", document["delimiter"])

    assert result.code == 0, result.err
    assert read_yaml(answers)["answers"] == {"owners": ["@octo", "@acme/core"]}


def test_an_empty_file_is_the_empty_answer(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    _write(document, b"")

    result = _set_file(capsys, answers, "repository", document["delimiter"])

    assert result.code == 0, result.err
    assert read_yaml(answers)["answers"] == {"repository": ""}


def test_a_relative_answers_file_finds_its_file_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    monkeypatch.chdir(answers.parent)
    document = _pending(capsys, Path(answers.name))
    _write(document, b"Suivi des stocks.\n")

    result = _set_file(capsys, Path(answers.name), "project-description", document["delimiter"])

    assert result.code == 0, result.err
    assert read_yaml(answers)["answers"] == {"project-description": "Suivi des stocks."}


def test_the_set_file_and_pending_of_one_call_print_the_next_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    _write(document, b"Suivi des stocks.\n")

    result = _set_file(capsys, answers, "project-description", document["delimiter"], "--pending")

    assert result.code == 0, result.err
    following = read_yaml(answers)["delimiter"]
    assert following not in (None, document["delimiter"])
    assert f'"answer_file": "{answers.parent / FOLDER / following}"' in result.out


def test_a_refused_answer_removes_its_file_and_keeps_the_delimiter(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    drawn = document["delimiter"]
    path = _write(document, b"une\ndeux\n")
    refused = _set_file(capsys, answers, "project-description", drawn)
    removed = not path.exists()
    _write(document, b"une seule ligne\n")

    retried = _set_file(capsys, answers, "project-description", drawn)

    assert refused.code == 2
    assert "one line" in refused.err
    assert UNREAD not in refused.err
    assert removed
    assert retried.code == 0, retried.err
    assert read_yaml(answers)["answers"] == {"project-description": "une seule ligne"}


def test_a_delimiter_serves_once_by_set_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    drawn = document["delimiter"]
    _write(document, b"Suivi des stocks.\n")
    first = _set_file(capsys, answers, "project-description", drawn)
    path = _write(document, b"Autre chose.\n")

    again = _set_file(capsys, answers, "project-description", drawn)

    assert first.code == 0, first.err
    assert again.code == 2
    assert UNREAD in again.err
    assert read_yaml(answers)["answers"] == {"project-description": "Suivi des stocks."}
    assert path.exists()


def test_an_answer_that_holds_the_delimiter_spends_it_and_removes_its_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The delimiter is out once an answer shows it: a new --pending draws the next (S39-3)."""
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    drawn = document["delimiter"]
    path = _write(document, f"avant {drawn} après\n".encode())
    refused = _set_file(capsys, answers, "project-description", drawn)
    removed = not path.exists()
    _write(document, b"Suivi des stocks.\n")

    again = _set_file(capsys, answers, "project-description", drawn)
    following = _pending(capsys, answers)
    _write(following, b"Suivi des stocks.\n")
    retried = _set_file(capsys, answers, "project-description", following["delimiter"])

    assert refused.code == 2
    assert "--pending" in refused.err
    assert drawn not in refused.err
    assert UNREAD not in refused.err
    assert removed
    assert again.code == 2
    assert UNREAD in again.err
    assert retried.code == 0, retried.err
    assert read_yaml(answers)["answers"] == {"project-description": "Suivi des stocks."}


# Refusals before the file is read: it stays as it is, and nothing is written.


def _refused_unread(result: Run, answers: Path, before: bytes, path: Path, content: bytes) -> None:
    assert result.code == 2
    assert result.out == ""
    assert UNREAD in result.err
    assert answers.read_bytes() == before
    if not path.is_symlink():
        assert path.read_bytes() == content


def test_set_file_takes_no_path(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The CLI finds the file itself: a path given by the command line is refused."""
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    before = answers.read_bytes()
    path = _write(document, b"Suivi des stocks.\n")

    result = run(
        capsys,
        str(answers),
        "--set-file",
        f"project-description={path}",
        "--delimiter",
        document["delimiter"],
    )

    _refused_unread(result, answers, before, path, b"Suivi des stocks.\n")
    assert "--set-file" in result.err


@pytest.mark.parametrize("mode", [0o755, 0o750, 0o701])
def test_set_file_refuses_a_folder_opened_since_pending(
    mode: int, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    before = answers.read_bytes()
    path = _write(document, b"Suivi des stocks.\n")
    path.parent.chmod(mode)

    result = _set_file(capsys, answers, "project-description", document["delimiter"])

    _refused_unread(result, answers, before, path, b"Suivi des stocks.\n")
    assert "0700" in result.err
    assert _mode(path.parent) == mode


def test_set_file_refuses_a_folder_made_a_link_since_pending(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    before = answers.read_bytes()
    folder = answers.parent / FOLDER
    moved = tmp_path / "moved"
    folder.rename(moved)
    folder.symlink_to(moved, target_is_directory=True)
    path = moved / document["delimiter"]
    path.write_bytes(b"Suivi des stocks.\n")

    result = _set_file(capsys, answers, "project-description", document["delimiter"])

    _refused_unread(result, answers, before, path, b"Suivi des stocks.\n")


def test_set_file_refuses_a_missing_folder(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    before = answers.read_bytes()
    (answers.parent / FOLDER / IGNORE).unlink()
    (answers.parent / FOLDER).rmdir()

    result = _set_file(capsys, answers, "project-description", document["delimiter"])

    assert result.code == 2
    assert UNREAD in result.err
    assert answers.read_bytes() == before
    assert "--pending" in result.err
    assert not (answers.parent / FOLDER).exists()


def test_a_file_that_is_a_link_is_refused_and_never_followed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    target = tmp_path / "elsewhere.txt"
    target.write_bytes(b"Texte d'un autre fichier du compte.\n")
    document = _pending(capsys, answers)
    before = answers.read_bytes()
    path = Path(document["answer_file"])
    path.symlink_to(target)

    result = _set_file(capsys, answers, "project-description", document["delimiter"])

    _refused_unread(result, answers, before, path, b"")
    assert target.read_bytes() == b"Texte d'un autre fichier du compte.\n"
    assert "Texte" not in result.err


def test_a_file_that_is_not_regular_is_refused_without_waiting(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    before = answers.read_bytes()
    os.mkfifo(document["answer_file"])

    result = _set_file(capsys, answers, "project-description", document["delimiter"])

    assert result.code == 2
    assert UNREAD in result.err
    assert answers.read_bytes() == before


def test_a_missing_file_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    before = answers.read_bytes()

    result = _set_file(capsys, answers, "project-description", document["delimiter"])

    assert result.code == 2
    assert UNREAD in result.err
    assert answers.read_bytes() == before


@pytest.mark.parametrize(
    "content", [b"x" * 4097, b"premi\xe8re ligne\n"], ids=["over-4096-bytes", "not-utf-8"]
)
def test_a_file_too_long_or_not_utf8_is_refused_and_removed(
    content: bytes, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    before = answers.read_bytes()
    path = _write(document, content)

    result = _set_file(capsys, answers, "project-description", document["delimiter"])

    assert result.code == 2
    assert UNREAD not in result.err
    assert answers.read_bytes() == before
    assert not path.exists()


# By the descriptor of the folder, never by the path alone (S40-2).


def test_a_file_of_another_account_is_refused_and_left(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    before = answers.read_bytes()
    path = _write(document, b"Suivi des stocks.\n")
    inode = path.stat().st_ino
    real_fstat = os.fstat

    def fstat(handle: int) -> os.stat_result:
        found = real_fstat(handle)
        if found.st_ino != inode:
            return found
        fields = list(found[:10])
        fields[4] = found.st_uid + 1
        return os.stat_result(fields)

    monkeypatch.setattr(os, "fstat", fstat)

    result = _set_file(capsys, answers, "project-description", document["delimiter"])

    _refused_unread(result, answers, before, path, b"Suivi des stocks.\n")
    assert "belong" in result.err


def _moving_folder(folder: Path, moved: Path, name: str) -> Any:
    """A one-time move: FOLDER goes to MOVED, and a new FOLDER holds a decoy named NAME."""
    done: list[bool] = []

    def move() -> None:
        if done:
            return
        done.append(True)
        folder.rename(moved)
        folder.mkdir(mode=FOLDER_MODE)
        (folder / name).write_bytes(b"Texte du leurre.\n")

    return move


def test_the_file_read_is_the_one_removed_when_the_folder_moves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    path = _write(document, b"Suivi des stocks.\n")
    moved = tmp_path / "moved"
    move = _moving_folder(path.parent, moved, path.name)
    real_read = os.read

    def read(handle: int, size: int) -> bytes:
        move()
        return real_read(handle, size)

    monkeypatch.setattr(os, "read", read)

    result = _set_file(capsys, answers, "project-description", document["delimiter"])

    assert result.code == 0, result.err
    assert read_yaml(answers)["answers"] == {"project-description": "Suivi des stocks."}
    assert not (moved / path.name).exists()
    assert path.read_bytes() == b"Texte du leurre.\n"


def test_the_file_is_opened_in_the_folder_checked_when_the_folder_moves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The move comes right after the check of the folder, by its path or by its descriptor."""
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    path = _write(document, b"Suivi des stocks.\n")
    inode = path.parent.stat().st_ino
    moved = tmp_path / "moved"
    move = _moving_folder(path.parent, moved, path.name)
    real_lstat, real_fstat = os.lstat, os.fstat

    def lstat(target: Any, *args: Any, **kwargs: Any) -> os.stat_result:
        found = real_lstat(target, *args, **kwargs)
        if found.st_ino == inode:
            move()
        return found

    def fstat(handle: int) -> os.stat_result:
        found = real_fstat(handle)
        if found.st_ino == inode:
            move()
        return found

    monkeypatch.setattr(os, "lstat", lstat)
    monkeypatch.setattr(os, "fstat", fstat)

    result = _set_file(capsys, answers, "project-description", document["delimiter"])

    assert result.code == 0, result.err
    assert read_yaml(answers)["answers"] == {"project-description": "Suivi des stocks."}
    assert not (moved / path.name).exists()
    assert path.read_bytes() == b"Texte du leurre.\n"


# What --pending removes, and what a refusal says of the file (S40-4).


def test_pending_removes_the_file_that_an_earlier_delimiter_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A file left unread, by a refusal or a session cut short, goes at the next --pending."""
    answers = answers_file(tmp_path / "notes")
    left = _write(_pending(capsys, answers), b"Suivi des stocks.\n")

    following = _pending(capsys, answers)

    assert not os.path.lexists(left)
    assert [path.name for path in left.parent.iterdir()] == [IGNORE]
    assert following["answer_file"] != str(left)


def test_pending_removes_only_the_names_that_a_delimiter_takes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    folder = answers.parent / FOLDER
    folder.mkdir(mode=FOLDER_MODE)
    left = [LEFT, "CELIAN_ANSWER_" + "0123456789abcdef" * 2]
    kept = [
        "notes.txt",
        "CELIAN_ANSWER_" + "A" * 32,
        "CELIAN_ANSWER_" + "0" * 31,
        "CELIAN_ANSWER_" + "0" * 33,
        "x" + LEFT,
        LEFT + ".bak",
    ]
    for name in (*left, *kept):
        (folder / name).write_bytes(b"kept\n")

    result = run(capsys, str(answers), "--pending")

    assert result.code == 0, result.err
    assert sorted(path.name for path in folder.iterdir()) == sorted([*kept, IGNORE])
    assert all((folder / name).read_bytes() == b"kept\n" for name in kept)


@pytest.mark.parametrize("target_is_folder", [False, True], ids=["to-a-file", "to-a-folder"])
def test_pending_removes_a_link_named_like_a_delimiter_and_never_follows_it(
    target_is_folder: bool, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    folder = answers.parent / FOLDER
    folder.mkdir(mode=FOLDER_MODE)
    target = tmp_path / "elsewhere"
    kept = target / "kept.txt" if target_is_folder else target
    kept.parent.mkdir(exist_ok=True)
    kept.write_bytes(b"Texte d'un autre fichier du compte.\n")
    (folder / LEFT).symlink_to(target, target_is_directory=target_is_folder)

    result = run(capsys, str(answers), "--pending")

    assert result.code == 0, result.err
    assert not os.path.lexists(folder / LEFT)
    assert kept.read_bytes() == b"Texte d'un autre fichier du compte.\n"


def test_pending_leaves_a_folder_named_like_a_delimiter(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """unlink removes no folder, and the CLI empties none: it stays as found."""
    answers = answers_file(tmp_path / "notes")
    inner = answers.parent / FOLDER / LEFT
    inner.mkdir(parents=True)
    inner.parent.chmod(FOLDER_MODE)
    (inner / "kept.txt").write_bytes(b"kept\n")

    result = run(capsys, str(answers), "--pending")

    assert result.code == 0, result.err
    assert (inner / "kept.txt").read_bytes() == b"kept\n"


def test_pending_removes_in_the_folder_it_checked_when_the_folder_moves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The move comes right after the check of the folder: the decoy at its path stays."""
    answers = answers_file(tmp_path / "notes")
    folder = answers.parent / FOLDER
    folder.mkdir(mode=FOLDER_MODE)
    (folder / LEFT).write_bytes(b"Suivi des stocks.\n")
    inode = folder.stat().st_ino
    moved = tmp_path / "moved"
    move = _moving_folder(folder, moved, LEFT)
    real_fstat = os.fstat

    def fstat(handle: int) -> os.stat_result:
        found = real_fstat(handle)
        if found.st_ino == inode:
            move()
        return found

    monkeypatch.setattr(os, "fstat", fstat)

    result = run(capsys, str(answers), "--pending")

    assert result.code == 0, result.err
    assert not (moved / LEFT).exists()
    assert (folder / LEFT).read_bytes() == b"Texte du leurre.\n"


def test_after_a_refusal_before_reading_the_same_answer_goes_at_the_next_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """What the skill does on `left unread`: --pending, then the same answer at the new path."""
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    left = _write(document, b"Suivi des stocks.\n")
    left.parent.chmod(0o755)
    refused = _set_file(capsys, answers, "project-description", document["delimiter"])
    following = _pending(capsys, answers)
    gone = not os.path.lexists(left)
    _write(following, b"Suivi des stocks.\n")

    retried = _set_file(capsys, answers, "project-description", following["delimiter"])

    assert refused.code == 2
    assert UNREAD in refused.err
    assert gone
    assert retried.code == 0, retried.err
    assert read_yaml(answers)["answers"] == {"project-description": "Suivi des stocks."}


@pytest.mark.parametrize(
    ("question", "content"),
    [
        pytest.param("project-name", b"Notes App\n", id="out-of-the-form"),
        pytest.param("targets", b"aws\n", id="choice-out-of-the-list"),
    ],
)
def test_a_refusal_of_the_answer_read_does_not_say_left_unread(
    question: str, content: bytes, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    path = _write(document, content)

    result = _set_file(capsys, answers, question, document["delimiter"])

    assert result.code == 2
    assert UNREAD not in result.err
    assert not os.path.lexists(path)


# The delimiter and the other options.


@pytest.mark.parametrize("given", [None, "CELIAN_ANSWER_" + "0" * 32])
def test_set_file_without_the_last_delimiter_is_refused_and_leaves_the_file(
    given: str | None, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    before = answers.read_bytes()
    path = _write(document, b"Suivi des stocks.\n")
    extra = [] if given is None else ["--delimiter", given]

    result = run(capsys, str(answers), "--set-file", "project-description", *extra)

    _refused_unread(result, answers, before, path, b"Suivi des stocks.\n")


@pytest.mark.parametrize(
    "arguments",
    [
        pytest.param(["--set-file", "project-name", "--set-file", "owners"], id="twice"),
        pytest.param(["--set-file", "project-name", "--set-stdin", "owners"], id="with-stdin"),
        pytest.param(["--set", "targets=local", "--set-file", "targets"], id="with-set"),
    ],
)
def test_set_file_is_refused_with_another_free_answer(
    arguments: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    answers = answers_file(tmp_path / "notes")
    document = _pending(capsys, answers)
    before = answers.read_bytes()
    path = _write(document, b"demo\n")
    # Standard input for the case with --set-stdin: the refusal must not depend on it.
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"demo\n"), encoding="utf-8"))

    result = run(capsys, str(answers), *arguments, "--delimiter", document["delimiter"])

    _refused_unread(result, answers, before, path, b"demo\n")
