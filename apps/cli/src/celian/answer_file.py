"""The file of a free answer, written by the agent and read by `celian answers --set-file` (spec 004, S39-2, S40-1, S40-2, S40-4).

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
  else may have put there;
- once checked, it loses every entry whose whole name has the form of a
  delimiter, a folder excepted (S40-4): the files of earlier delimiters,
  left by a refusal before reading or by a session cut short, would
  otherwise stay there. The listing goes by the descriptor of the folder,
  os.listdir: "This function can also support specifying a file descriptor;
  the file descriptor must refer to a directory"; os.stat with dir_fd and
  follow_symlinks=False tells a folder from the rest, "to stat a symlink add
  the argument follow_symlinks=False"; and os.unlink removes, "If path is a
  directory, an OSError is raised"
  (<https://docs.python.org/3/library/os.html>, Python 3.15.2, read on
  2026-12-07). A link of that form is removed, never followed.
- made or found, it gets a .gitignore that holds `*` when it has none (S41-4,
  S47-8): a session cut between the write and `--set-file` leaves the file of
  the answer until the next `--pending`, and in a Git repository `git add -A`
  would take it. A folder that a plugin 0.1.x made has none. The file is made
  by the descriptor of the folder with O_CREAT, O_EXCL and O_NOFOLLOW, so a
  name already taken, a link or a dangling link included, is left as it is:
  "If O_CREAT and O_EXCL are set, open() shall fail if the file exists", and
  "If O_EXCL and O_CREAT are set, and path names a symbolic link, open() shall
  fail and set errno to [EEXIST], regardless of the contents of the symbolic
  link" (<https://pubs.opengroup.org/onlinepubs/9799919799/functions/open.html>,
  read on 2026-12-14). "An asterisk "*" matches anything except a slash", and
  "These patterns match relative to the location of the `.gitignore` file"
  (<https://git-scm.com/docs/gitignore>, Git 2.55.0, read on 2026-12-08).

The file at `--set-file`, checked by descriptors and never by its path alone
(S40-2):

- the folder is opened with O_DIRECTORY, "If path is not a directory, cause
  open() to fail", and O_NOFOLLOW, "If the trailing component (i.e.,
  basename) of path is a symbolic link, then the open fails, with the error
  ELOOP" (<https://man7.org/linux/man-pages/man2/open.2.html>, man-pages
  6.19, read on 2026-12-07); fstat of that descriptor then says that the user
  owns it and that it is at mode 0700 already: a folder opened between the
  two calls is refused, not repaired;
- the file is opened relative to that descriptor (dir_fd: "the path to
  operate on should be relative; path will then be relative to that
  directory", <https://docs.python.org/3/library/os.html>, Python 3.15.2,
  read on 2026-12-07), with O_NOFOLLOW, and with O_NONBLOCK so that a pipe in
  its place is refused instead of waiting; fstat says that it is a regular
  file of the user, of MAX_BYTES bytes at most;
- it is removed relative to the same descriptor, so a folder moved or
  replaced in the meantime never makes the CLI remove another file.

The file is removed once read, whatever the answer gives, a file too long
included. A file that is not read, because a check above fails, is left as it
is, and the refusal says so: AnswerFileRefused, "left unread" in the message
of the CLI. The next `--pending` removes it.
"""

from __future__ import annotations

import os
import re
import stat
from pathlib import Path

# A hidden name, so that no project name of the interview (a lowercase
# letter first) can take it, and one that says what it holds.
FOLDER_NAME = ".celian-answer-files"
FOLDER_MODE = 0o700
PERMISSIONS = 0o777
CLOEXEC = getattr(os, "O_CLOEXEC", 0)
FOLDER_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | CLOEXEC
FILE_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | CLOEXEC
IGNORE_FLAGS = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | CLOEXEC
IGNORE_FILE = ".gitignore"
IGNORE_ALL = b"*\n"


class AnswerFileRefused(Exception):
    """The file of the answer is left unread: exit code 2."""


class AnswerTooLong(Exception):
    """The file of the answer holds more than the bound: it is removed, exit code 2."""


class AnswerFolderRefused(Exception):
    """The folder of the answer files cannot be used: exit code 2."""


def answer_folder(answers: Path) -> Path:
    """The folder of the answer files, beside the answers file, as an absolute path."""
    return answers.absolute().parent / FOLDER_NAME


def prepare_folder(folder: Path, leftover: re.Pattern[str]) -> None:
    """FOLDER made at mode 0700, or closed again to it, then rid of the files LEFTOVER names.

    A link, a file or a folder of another account is refused (S40-1). The
    files left are those of earlier delimiters, that no refusal before
    reading removed (S40-4).
    """
    if not ({os.open, os.stat} <= os.supports_dir_fd and {os.listdir} <= os.supports_fd):
        raise AnswerFolderRefused("this system cannot list a folder by its descriptor")
    try:
        os.mkdir(folder, FOLDER_MODE)
    except FileExistsError:
        pass  # what is there is checked below, without following a link
    try:
        handle = os.open(folder, FOLDER_FLAGS)
    except OSError as exc:
        raise AnswerFolderRefused(
            f"{folder} is a link or not a folder: remove it yourself, or run from another folder"
        ) from exc
    try:
        found = os.fstat(handle)
        if found.st_uid != os.getuid():
            raise AnswerFolderRefused(
                f"{folder} does not belong to you: remove it yourself, or run from another folder"
            )
        if stat.S_IMODE(found.st_mode) & PERMISSIONS != FOLDER_MODE:
            os.fchmod(handle, FOLDER_MODE)
        _write_ignore(handle)
        _remove_leftovers(handle, leftover)
    finally:
        os.close(handle)


def _write_ignore(folder: int) -> None:
    """A .gitignore that hides every file, in the folder of the descriptor (S41-4)."""
    try:
        handle = os.open(IGNORE_FILE, IGNORE_FLAGS, 0o600, dir_fd=folder)
    except FileExistsError:
        return  # a .gitignore, or a link in its place: left as it is, never followed
    try:
        os.write(handle, IGNORE_ALL)
    finally:
        os.close(handle)


def _remove_leftovers(folder: int, leftover: re.Pattern[str]) -> None:
    """Each entry of the folder of the descriptor whose whole name LEFTOVER matches, removed.

    A folder is left as found: unlink removes none, and the CLI empties none.
    A link is removed itself, never followed: the stat does not follow it, and
    unlink never does.
    """
    for name in os.listdir(folder):
        if leftover.fullmatch(name) is None:
            continue
        try:
            found = os.stat(name, dir_fd=folder, follow_symlinks=False)
        except FileNotFoundError:
            continue  # gone since the listing: the end sought
        if not stat.S_ISDIR(found.st_mode):
            _remove(folder, name)


def read_answer(folder: Path, name: str, max_bytes: int) -> bytes:
    """The bytes of the file NAME of FOLDER, at most MAX_BYTES, then the file removed (S40-2)."""
    if not {os.open, os.unlink} <= os.supports_dir_fd:
        raise AnswerFileRefused("this system cannot open a file by the descriptor of its folder")
    if not name or "/" in name or name in (".", ".."):
        raise AnswerFileRefused("the file of the answer is named after the delimiter")
    handle = _open_closed_folder(folder)
    try:
        return _take(handle, name, max_bytes)
    finally:
        os.close(handle)


def _open_closed_folder(folder: Path) -> int:
    """The descriptor of FOLDER, once it is a folder of the user at mode 0700."""
    try:
        handle = os.open(folder, FOLDER_FLAGS)
    except FileNotFoundError as exc:
        raise AnswerFileRefused(
            "the folder of the answer files does not exist: run --pending again"
        ) from exc
    except OSError as exc:
        raise AnswerFileRefused("the folder of the answer files is a link or not a folder") from exc
    try:
        _check_closed(os.fstat(handle))
    except BaseException:
        os.close(handle)
        raise
    return handle


def _check_closed(found: os.stat_result) -> None:
    if found.st_uid != os.getuid():
        raise AnswerFileRefused("the folder of the answer files does not belong to you")
    if stat.S_IMODE(found.st_mode) & PERMISSIONS != FOLDER_MODE:
        raise AnswerFileRefused(
            "the folder of the answer files must be closed to others, mode 0700: "
            "run --pending again"
        )


def _take(folder: int, name: str, max_bytes: int) -> bytes:
    """The bytes of the regular file NAME of the user, read once, then removed."""
    try:
        handle = os.open(name, FILE_FLAGS, dir_fd=folder)
    except FileNotFoundError as exc:
        raise AnswerFileRefused("the file of the answer does not exist: write it first") from exc
    except OSError as exc:
        raise AnswerFileRefused("the file of the answer is a link or cannot be opened") from exc
    try:
        found = os.fstat(handle)
        if not stat.S_ISREG(found.st_mode):
            raise AnswerFileRefused("the file of the answer is not a regular file")
        if found.st_uid != os.getuid():
            raise AnswerFileRefused("the file of the answer does not belong to you")
        try:
            if found.st_size > max_bytes:
                raise AnswerTooLong(f"the answer holds more than {max_bytes} bytes")
            return _read(handle, max_bytes + 1)
        finally:
            _remove(folder, name)
    finally:
        os.close(handle)


def _remove(folder: int, name: str) -> None:
    """NAME removed from the folder of the descriptor; unlink never follows a link."""
    try:
        os.unlink(name, dir_fd=folder)
    except FileNotFoundError:
        pass  # already gone: the end sought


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
