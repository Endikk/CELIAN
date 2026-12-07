"""The file of a free answer, written by the agent and read by `celian answers --set-file` (spec 004, S39-2).

The text of the tech lead no longer goes through the shell (decision of the
DSI of 2026-12-07). The skill `start` writes it with the Write tool of Claude
Code in a file of a folder at mode 0700, under CLAUDE_PLUGIN_DATA, that the
launcher of the plugin makes; the command line carries the id of the
question, the delimiter and the path, nothing else.

This module reads that file and holds it to what the skill writes:

- an absolute path whose last part is the delimiter that the last `--pending`
  drew: each answer has a new file, so the Write tool never has to replace
  one, and a file left from an older question does not match;
- a folder that is a folder, not a link, owned by the user and closed to
  others: the current folder of the session, which a cloned repository can
  fill with links, does not pass;
- a regular file, opened with O_NOFOLLOW: "If the trailing component (i.e.,
  basename) of path is a symbolic link, then the open fails with the error
  ELOOP" (<https://man7.org/linux/man-pages/man2/open.2.html>, man-pages
  6.19, read on 2026-12-07); and with O_NONBLOCK, so that a pipe in its place
  is refused instead of waiting;
- at most MAX_BYTES bytes.

The file is removed once read, whatever the answer gives. A file that is not
read, because a check above fails, is left as it is.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path


class AnswerFileRefused(Exception):
    """The file of the answer cannot be read: exit code 2."""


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
        raise AnswerFileRefused("the folder of the answer does not exist") from exc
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
