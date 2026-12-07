"""Git, the process the CLI starts besides the closed table of toolrun.py (spec 002, T057, T060; FR-018; spec 004, T013).

Git runs with a reduced environment: a cleaned PATH and HOME only, plus
GIT_INDEX_FILE when a caller names an index file of its own. A variable
such as GIT_DIR, set by a Git hook that runs the CLI, would otherwise send the
command to the wrong repository. The PATH keeps absolute folders outside the
repository alone, so a `git` written in the project never runs (verdict of
[SECU] of 2026-12-05, RS-07, point 2f). No shell, no network: the commands used
here read or create a local repository, from a closed list of subcommands that
the static test of test_no_cloud_no_secret.py holds. Each call has a ceiling.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from celian.toolrun import clean_path

GIT_TIMEOUT_S = 300


class GitFailed(Exception):
    """A Git command exited with an error: the message is its error output."""


def run_git(repo: Path, *args: str, index: Path | None = None) -> str:
    """Run `git <args>` in `repo` and return its output without the final newline.

    `index` names an index file of the CLI instead of the one of the repository
    (GIT_INDEX_FILE): `celian update` records the tree for `check` without
    touching the index of the team (spec 004, E33-18).
    """
    done = _run(repo, args, index)
    if done.returncode != 0:
        raise GitFailed(_failure(args, done))
    return done.stdout.rstrip("\n")


def git_says_yes(repo: Path, *args: str) -> bool:
    """Run a Git command that answers by its exit code: 0 is yes, 1 is no, any other a failure.

    `git merge-base --is-ancestor` answers that way (spec 003, T018).
    """
    done = _run(repo, args, None)
    if done.returncode in (0, 1):
        return done.returncode == 0
    raise GitFailed(_failure(args, done))


def _run(
    repo: Path, args: tuple[str, ...], index: Path | None
) -> subprocess.CompletedProcess[str]:
    own_index = {"GIT_INDEX_FILE": str(index.resolve())} if index is not None else {}
    environment = {"PATH": clean_path(repo), "HOME": os.environ.get("HOME", ""), **own_index}
    try:
        return subprocess.run(
            ["git", *args],
            cwd=repo,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=GIT_TIMEOUT_S,
        )
    except subprocess.TimeoutExpired as exc:
        raise GitFailed(f"git {args[0]}: no answer after {GIT_TIMEOUT_S} s") from exc
    except OSError as exc:
        raise GitFailed(f"git cannot run: {exc}") from exc


def _failure(args: tuple[str, ...], done: subprocess.CompletedProcess[str]) -> str:
    detail = " ".join(done.stderr.split()) or f"exit code {done.returncode}"
    return f"git {args[0]}: {detail}"
