"""The tree of the render, the zone of the agent and the state of `.git/` (spec 004, T013; D32; RS-07, verdict of [SECU]).

`celian generate` records the tree of the render in `.git/celian/base-tree`:
every file goes to the index (`git add -A`), then `git write-tree` gives its
SHA. Nothing is committed. `celian check` takes the same snapshot and compares
it with that tree. The agent may add or change a direct child of `docs/adr/`
in Markdown, and change the spec; any other change, an ignored file included,
is outside its zone. The outputs of the checks escape the comparison: `.task/`,
the fingerprints of Task. A change that a check made itself is recorded, so
that the next pass blames the blueprint and not the agent.

Before Git reads the index, `.git/config` holds only keys of an allow list,
`.git/hooks/` only the samples and the two hooks of pre-commit, and
`.git/info/attributes` does not exist: `core.fsmonitor`, a filter or a hook
would otherwise run a command of the repository.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from celian.gitrun import GitFailed, run_git
from celian.toolrun import AGENT_PATH

STATE = Path(".git") / "celian"
BASE_TREE = "base-tree"
CHECKS_LEFT = "checks-left.json"
LOGS = "logs"
SPEC_FILE = "celian.spec.yaml"
CHECK_OUTPUTS = (".task/",)
PRIVATE_FILE = 0o600
PRIVATE_FOLDER = 0o700
REGULAR_MODES = frozenset({"100644", "100755"})
TREE_ID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
# What `git init` writes, read in the sources of Git 2.54.0 (setup.c,
# compat/precompose_utf8.c) and on the machine, plus the remote and its branch
# that the delivery adds (verdict, point 2c; E33-5).
ALLOWED_CONFIG = frozenset(
    {"core.repositoryformatversion", "core.filemode", "core.bare", "core.logallrefupdates"}
    | {"core.ignorecase", "core.precomposeunicode", "core.symlinks"}
    | {"extensions.objectformat", "extensions.refstorage"}
)
ALLOWED_CONFIG_PATTERNS = (
    re.compile(r"remote\..+\.(?:url|fetch)"),
    re.compile(r"branch\..+\.(?:remote|merge)"),
)
ALLOWED_HOOKS = frozenset({"pre-commit", "commit-msg"})


@dataclass(frozen=True)
class Problem:
    """A file of `.git/` that is not as `git init` and pre-commit leave it."""

    file: str
    detail: str


@dataclass(frozen=True)
class Left:
    """What the checks of the previous passes changed: the tree after them, the ignored files."""

    tree: str | None = None
    ignored: tuple[str, ...] = ()


@dataclass(frozen=True)
class Zone:
    outside: tuple[str, ...]
    left_by_checks: tuple[str, ...]
    agent_files: tuple[str, ...]


def write_private(path: Path, text: str) -> None:
    """Write a file of the state, 0600, never through a link."""
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, PRIVATE_FILE)
    try:
        os.fchmod(descriptor, PRIVATE_FILE)
        os.write(descriptor, text.encode("utf-8"))
    finally:
        os.close(descriptor)


def private_folder(path: Path) -> Path:
    path.mkdir(mode=PRIVATE_FOLDER, exist_ok=True)
    path.chmod(PRIVATE_FOLDER)
    return path


def snapshot(project: Path) -> str:
    """Every file that is not ignored goes to the index; the SHA of the tree it makes."""
    run_git(project, "add", "-A")
    return run_git(project, "write-tree")


def record_base_tree(project: Path) -> str:
    tree = snapshot(project)
    write_private(private_folder(project / STATE) / BASE_TREE, tree + "\n")
    return tree


def read_base_tree(project: Path) -> str | None:
    path = project / STATE / BASE_TREE
    if path.is_symlink() or not path.is_file():
        return None
    text = path.read_text(encoding="utf-8").strip()
    return text if TREE_ID.fullmatch(text) else None


def read_left(project: Path) -> Left:
    path = project / STATE / CHECKS_LEFT
    if path.is_symlink() or not path.is_file():
        return Left()
    data = json.loads(path.read_text(encoding="utf-8"))
    return Left(data.get("tree"), tuple(data.get("ignored", ())))


def write_left(project: Path, left: Left) -> None:
    text = json.dumps({"tree": left.tree, "ignored": list(left.ignored)}, indent=2)
    write_private(project / STATE / CHECKS_LEFT, text + "\n")


def changes(project: Path, old: str, new: str) -> dict[str, tuple[str, str]]:
    """Path to (status, new mode) between two trees, renames shown as a removal and an addition."""
    out = run_git(project, "diff", "--raw", "--no-renames", "--no-abbrev", "-z", old, new)
    fields = [field for field in out.split("\0") if field]
    found: dict[str, tuple[str, str]] = {}
    for header, path in zip(fields[0::2], fields[1::2], strict=True):
        parts = header.lstrip(":").split()
        found[path] = (parts[4], parts[1])
    return found


def ignored(project: Path) -> tuple[str, ...]:
    """The ignored files and folders, outside the outputs of the checks."""
    out = run_git(
        project, "status", "--porcelain=v1", "-z", "--ignored=matching", "--untracked-files=all"
    )
    paths = [entry[3:] for entry in out.split("\0") if entry.startswith("!! ")]
    return tuple(sorted(path for path in paths if not path.startswith(CHECK_OUTPUTS)))


def is_agent_change(path: str, status: str, mode: str) -> bool:
    if path == SPEC_FILE:
        return status == "M" and mode in REGULAR_MODES
    return status in {"A", "M"} and mode in REGULAR_MODES and bool(AGENT_PATH.fullmatch(path))


def zone(project: Path, base: str, current: str, left: Left) -> Zone:
    found = changes(project, base, current)
    agent = sorted(
        path for path, (status, mode) in found.items() if is_agent_change(path, status, mode)
    )
    others = sorted(set(found) - set(agent))
    since_left = set(changes(project, left.tree, current)) if left.tree else set(others)
    files_left = [path for path in others if path not in since_left]
    outside = [path for path in others if path in since_left]
    for path in ignored(project):
        (files_left if path in left.ignored else outside).append(path)
    adr = tuple(path for path in agent if path != SPEC_FILE)
    return Zone(tuple(outside), tuple(files_left), adr)


def repository_problems(project: Path) -> list[Problem]:
    """What in `.git/` could run a command or hide a change, before Git reads the index."""
    git_dir = project / ".git"
    problems = [
        Problem(f".git/{name}", "is a link")
        for name in ("celian", f"celian/{LOGS}")
        if (git_dir / name).is_symlink()
    ]
    problems.extend(_config_problems(project))
    problems.extend(_hook_problems(git_dir / "hooks"))
    attributes = git_dir / "info" / "attributes"
    if attributes.exists() or attributes.is_symlink():
        problems.append(Problem(".git/info/attributes", "must not exist"))
    return problems


def _allowed_key(key: str) -> bool:
    return key in ALLOWED_CONFIG or any(
        pattern.fullmatch(key) for pattern in ALLOWED_CONFIG_PATTERNS
    )


def _config_problems(project: Path) -> list[Problem]:
    try:
        listing = run_git(project, "config", "--local", "--list", "-z")
    except GitFailed as exc:
        return [Problem(".git/config", f"cannot be read: {exc}")]
    keys = [entry.split("\n", 1)[0] for entry in listing.split("\0") if entry]
    return [
        Problem(".git/config", f"key {key} is not allowed")
        for key in keys
        if not _allowed_key(key)
    ]


def _hook_problems(hooks: Path) -> list[Problem]:
    if not hooks.is_dir():
        return []
    problems = []
    for entry in sorted(hooks.iterdir()):
        sample = entry.name.endswith(".sample") and entry.is_file() and not entry.is_symlink()
        if not sample and entry.name not in ALLOWED_HOOKS:
            problems.append(Problem(f".git/hooks/{entry.name}", "hook not allowed"))
    return problems
