"""The file of a free answer, written by the agent and read by `celian answers --set-file` (spec 004, S39-2, S40-1).

The text of the tech lead no longer goes through the shell (decision of the
DSI of 2026-12-07, S39-2). The skill `start` writes it with the Write tool of
Claude Code in a file, and the command line carries the id of the question
and the delimiter, nothing else.

Where the file lives (S40-1, decision of the DSI of 2026-12-07). Not under
CLAUDE_PLUGIN_DATA, in `~/.claude/`: Claude Code protects that folder, asks
the tech lead for each write there in the modes `default` and `acceptEdits`,
and its prompt can open the whole folder, settings included, for the
session. The file lives in FOLDER_NAME, beside the answers file, in the
working folder of the session. `--pending` makes that folder and prints the
path of the file to write; `--set-file ID` builds the same path again from
the answers file and the delimiter, so the command line names no file.

The folder at `--pending`:

- missing, it is made at mode 0700;
- found as a folder of the user open to others, it is closed again to 0700.
  Git records no mode for a folder: an index entry is a regular file, a
  symbolic link or a gitlink, "Only 0755 and 0644 are valid for regular
  files" (<https://git-scm.com/docs/index-format>, read on 2026-12-07), so a
  folder that a clone brings has the mode of the checkout, never 0700.
  Closing it is safe: its owner is the user, the change is made on the folder
  opened without following a link, and every file the CLI reads there is
  named after a delimiter drawn after the folder was closed;
- found as a link, an object that is not a folder, or a folder of another
  account, it is refused: the CLI neither follows nor removes what someone
  else may have put there.

The file at `--set-file`:

- its folder must already be a folder, not a link, of the user, at mode
  0700: a folder opened between the two calls is refused, not repaired;
- the file is regular, opened with O_NOFOLLOW: "If the trailing component
  (i.e., basename) of path is a symbolic link, then the open fails with the
  error ELOOP" (<https://man7.org/linux/man-pages/man2/open.2.html>,
  man-pages 6.19, read on 2026-12-07); and with O_NONBLOCK, so that a pipe in
  its place is refused instead of waiting;
- at most MAX_BYTES bytes.

The file is removed once read, whatever the answer gives. A file that is not
read, because a check above fails, is left as it is.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

# A hidden name, so that no project name of the interview (a lowercase
# letter first) can take it, and one that says what it holds.
FOLDER_NAME = ".celian-answer-files"
FOLDER_MODE = 0o700
PERMISSIONS = 0o777


class AnswerFileRefused(Exception):
    """The file of the answer cannot be read: exit code 2."""


class AnswerFolderRefused(Exception):
    """The folder of the answer files cannot be used: exit code 2."""


def answer_folder(answers: Path) -> Path:
    """The folder of the answer files, beside the answers file, as an absolute path."""
    return answers.absolute().parent / FOLDER_NAME


def prepare_folder(folder: Path) -> None:
    """FOLDER made at mode 0700, or closed again to it; a link, a file or a stranger refused."""
    try:
        os.mkdir(folder, FOLDER_MODE)
    except FileExistsError:
        pass  # what is there is checked below, without following a link
    handle = _open_folder(folder)
    try:
        found = os.fstat(handle)
        if found.st_uid != os.getuid():
            raise AnswerFolderRefused(
                f"{folder} does not belong to you: remove it, the next --pending makes it again"
            )
        if stat.S_IMODE(found.st_mode) & PERMISSIONS != FOLDER_MODE:
            os.fchmod(handle, FOLDER_MODE)
    finally:
        os.close(handle)


def _open_folder(folder: Path) -> int:
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
    try:
        return os.open(folder, flags)
    except OSError as exc:
        raise AnswerFolderRefused(
            f"{folder} is a link or not a folder: remove it, the next --pending makes it again"
        ) from exc


def read_answer_file(path: Path, delimiter: str, max_bytes: int) -> bytes:
    """The bytes of the file PATH, at most MAX_BYTES + 1, then the file removed."""
    if not path.is_absolute():
        raise AnswerFileRefused("--set-file needs an absolute path")
    if path.name != delimiter:
        raise AnswerFileRefused(
            "the file of the answer is named after the delimiter of the last --pending"
        )
    _check_folder(path.parent)
    handle = _open(path)
    try:
        if not stat.S_ISREG(os.fstat(handle).st_mode):
            raise AnswerFileRefused("the file of the answer is not a regular file")
        try:
            return _read(handle, max_bytes + 1)
        finally:
            path.unlink(missing_ok=True)
    finally:
        os.close(handle)


def _check_folder(folder: Path) -> None:
    try:
        found = os.lstat(folder)
    except FileNotFoundError as exc:
        raise AnswerFileRefused(
            "the folder of the answer does not exist: run --pending again"
        ) from exc
    if not stat.S_ISDIR(found.st_mode):
        raise AnswerFileRefused("the folder of the answer is not a folder: a link is refused")
    if found.st_uid != os.getuid():
        raise AnswerFileRefused("the folder of the answer does not belong to you")
    if stat.S_IMODE(found.st_mode) & 0o077:
        raise AnswerFileRefused("the folder of the answer must be closed to others, mode 0700")


def _open(path: Path) -> int:
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0)
    try:
        return os.open(path, flags)
    except FileNotFoundError as exc:
        raise AnswerFileRefused("the file of the answer does not exist: write it first") from exc
    except OSError as exc:
        raise AnswerFileRefused("the file of the answer is a link or cannot be opened") from exc


def _read(handle: int, limit: int) -> bytes:
    chunks: list[bytes] = []
    size = 0
    while size < limit:
        chunk = os.read(handle, limit - size)
        if not chunk:
            break
        chunks.append(chunk)
        size += len(chunk)
    return b"".join(chunks)
