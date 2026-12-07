"""`celian update`: bring a generated project from blueprint N to N+1 (spec 003, T018; FR-008, FR-009; D26).

The contract is specs/003-validation-pipeline/contracts/cli-update.md. Every
check runs before the first call to Copier, in the order of the contract, and
a refusal writes nothing: Copier clones `_src_path` before it checks anything
itself (R2, Q2), so the CLI checks it first (ADR-002, condition 4).

The update is `run_update` of Copier, in the context of copier_run. Copier
returns normally when a conflict is left (ADR-002, condition 9), and removes
without a word a file that N+1 drops even when the project changed it
(`_remove_old_files`, R2, Q2). The checks after the call therefore read Git
and the tree, not Copier: the index, the conflict markers of the files that
changed, the `*.rej` files, and each removed file against its render at N.

Exit codes: 0 updated without conflict, or nothing to do; 1 the spec is
refused at N+1, nothing written; 2 a refusal before writing, or a failure of
Copier or Git; 3 updated, conflicts left to resolve.

On code 0 alone, the tree of reference of `celian check` is recorded again,
through an index of the CLI so that the index of the team does not move, and
the count of its corrections goes back to zero (spec 004, E33-18).
"""

from __future__ import annotations

import os
import re
import shlex
import stat
import sys
import tempfile
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from celian import copier_run, guards, project_tree
from celian.catalog import Catalog, catalog_stamp
from celian.check import check_spec
from celian.exitcodes import EXIT_CONFLICT, EXIT_ENVIRONMENT, EXIT_OK
from celian.generate import LOCK_FILE, SPEC_COPY, Steps, default_blueprint_ref, lock_text
from celian.git_context import CELIAN_URL
from celian.gitrun import GitFailed, git_says_yes, run_git
from celian.resolve import Resolution
from celian.strict_yaml import load_document

ANSWERS_FILE = ".copier-answers.yml"
READ_BACK = (ANSWERS_FILE, LOCK_FILE, SPEC_COPY)
LOCK_MODE = 0o644
CONDITION_4 = "ADR-002, condition 4"
FULL_SHA = re.compile(r"[0-9a-f]{40}")
TAG = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+")
DESCRIBED = re.compile(r"(?P<tag>v[0-9]+\.[0-9]+\.[0-9]+)-[0-9]+-g(?P<sha>[0-9a-f]{40})")
COMMIT_FORMS = "a full SHA, vX.Y.Z or vX.Y.Z-<n>-g<full SHA>"
MARKERS = (b"<<<<<<< ", b">>>>>>> ")
REJECTED = ".rej"
REMOVED = "removed by the blueprint, changed by the project"
SHOWN_LIMIT = 80
NAMES_SHOWN = 5
AFTER_A_FAILURE = (
    "the working tree was clean before the update, and git status lists what was written"
)


@dataclass(frozen=True)
class UpdateRequest:
    """What `update` needs. `celian_root` is the repository of CELIAN, the source of N and N+1."""

    project: Path
    blueprint_ref: str | None
    celian_root: Path
    schema: Path
    catalog: Path


class Refused(Exception):
    """A check before Copier refuses: the field or the step, then the reason."""

    def __init__(self, field: str, reason: str) -> None:
        super().__init__(f"{field}: {reason}")


@dataclass(frozen=True)
class _Commits:
    old: str
    new: str
    answers: Mapping[str, Any]


def update(request: UpdateRequest) -> int:
    steps = Steps()
    try:
        with steps.step("checks"):
            commits = _checks(request)
    except Refused as exc:
        return _error(str(exc))
    except (GitFailed, OSError) as exc:
        return _error(f"checks: {exc}")
    with steps.step("validate"):
        checked = check_spec(
            request.project / SPEC_COPY,
            str(request.project / SPEC_COPY),
            request.schema,
            request.catalog,
        )
    for line in checked.lines:
        print(line, file=sys.stderr)
    if checked.code != EXIT_OK or checked.resolution is None or checked.catalog is None:
        return checked.code
    if commits.old == commits.new:
        message = f"ok: {request.project}: already at {commits.new}"
        return _restart_check(request.project, steps, message)
    try:
        conflicts = _apply(
            request, commits, checked.data, checked.resolution, checked.catalog, steps
        )
    except (copier_run.RenderFailed, GitFailed, OSError) as exc:
        return _error(f"update: {exc}; {AFTER_A_FAILURE}")
    for line in conflicts:
        print(f"conflict: {line}", file=sys.stderr)
    if conflicts:
        return EXIT_CONFLICT
    message = f"ok: {request.project}: {commits.old} -> {commits.new}"
    return _restart_check(request.project, steps, message)


def _restart_check(project: Path, steps: Steps, message: str) -> int:
    """Code 0 only: a new tree of reference for `celian check`, its count at zero (E33-18)."""
    try:
        with steps.step("check-state"):
            project_tree.restart_after_update(project)
    except (GitFailed, OSError) as exc:
        return _error(f"check-state: {exc}; the update itself is written")
    print(message)
    return EXIT_OK


def _error(line: str) -> int:
    print(f"error: {line}", file=sys.stderr)
    return EXIT_ENVIRONMENT


# The checks before Copier, in the order of the contract.


def _checks(request: UpdateRequest) -> _Commits:
    problems = guards.environment_refusals()
    if problems:
        raise Refused("environment", "; ".join(problems))
    project = request.project
    _repository(project)
    _clean(project)
    _regular_files(project)
    answers = _answers(project)
    source = answers.get("_src_path")
    if source != CELIAN_URL:
        raise Refused(
            "_src_path",
            f"{_shown(source)} is not {CELIAN_URL}: only a project generated from CELIAN "
            f"is updated ({CONDITION_4})",
        )
    new = _new_commit(request)
    old = _old_commit(answers.get("_commit"), request.celian_root, new, project)
    _no_code(request.celian_root, new, "--blueprint-ref")
    _no_code(request.celian_root, old, "_commit")
    kept = {key: value for key, value in answers.items() if not str(key).startswith("_")}
    return _Commits(old, new, kept)


def _repository(project: Path) -> None:
    shown = str(project)
    if not project.is_dir():
        raise Refused(shown, "not a directory")
    try:
        top = run_git(project, "rev-parse", "--show-toplevel")
    except GitFailed as exc:
        raise Refused(shown, f"not in a Git repository ({exc})") from exc
    if Path(top).resolve() != project.resolve():
        raise Refused(shown, f"not the root of its Git repository, which is {top}")
    try:
        run_git(project, "rev-parse", "--verify", "--quiet", "HEAD^{commit}")
    except GitFailed as exc:
        raise Refused(shown, "the repository has no commit: commit the generated project first") from exc


def _clean(project: Path) -> None:
    entries = _status(project, "--untracked-files=all")
    if not entries:
        return
    names = [path for _, path in entries]
    more = ", ..." if len(names) > NAMES_SHOWN else ""
    raise Refused(
        "working tree",
        f"{project} has changes that are not committed ({', '.join(names[:NAMES_SHOWN])}{more}): "
        "commit or stash them first",
    )


def _regular_files(project: Path) -> None:
    """Each file that update reads back is a regular file, by lstat, before any read (E22-12).

    A link may lead out of the project, and a refusal quotes a little of what
    it read; a FIFO blocks the read. A missing file is left to the check that
    reads it.
    """
    for name in READ_BACK:
        try:
            mode = (project / name).lstat().st_mode
        except FileNotFoundError:
            continue
        if not stat.S_ISREG(mode):
            raise Refused(
                name,
                f"not a regular file ({_kind(mode)}): celian update reads only the regular "
                "file that celian generate wrote",
            )


def _kind(mode: int) -> str:
    if stat.S_ISLNK(mode):
        return "a symbolic link"
    if stat.S_ISDIR(mode):
        return "a directory"
    return "a special file"


def _answers(project: Path) -> Mapping[str, Any]:
    data = _document(project, ANSWERS_FILE)
    if not isinstance(data, dict):
        raise Refused(ANSWERS_FILE, "not a mapping of answers")
    return data


def _document(project: Path, name: str) -> Any:
    path = project / name
    if not path.is_file():
        raise Refused(name, f"missing from {project}: it is written by celian generate")
    loaded = load_document(path, name)
    if loaded.findings:
        first = loaded.findings[0]
        raise Refused(name, f"{first.path}: [{first.rule}] {first.message}")
    return loaded.data


def _new_commit(request: UpdateRequest) -> str:
    root = request.celian_root
    try:
        ref = request.blueprint_ref or default_blueprint_ref(root)
    except GitFailed as exc:
        raise Refused("--blueprint-ref", f"cannot read HEAD of {root}: {exc}") from exc
    problems = guards.ref_refusals(ref)
    if problems:
        raise Refused("--blueprint-ref", problems[0])
    sha = ref.lower()
    if _commit_of(root, sha) != sha:
        raise Refused("--blueprint-ref", f"{sha} is not a commit of {root}")
    return sha


def _old_commit(value: object, root: Path, new: str, project: Path) -> str:
    old = _resolve(value, root)
    locked = _document(project, LOCK_FILE)
    sha = locked.get("blueprint_sha") if isinstance(locked, dict) else None
    if not isinstance(sha, str) or not FULL_SHA.fullmatch(sha):
        raise Refused(LOCK_FILE, f"blueprint_sha {_shown(sha)} is not a full commit SHA")
    if old != sha:
        raise Refused(
            "_commit",
            f"{ANSWERS_FILE} names {old} and {LOCK_FILE} names {sha}: the two files must agree",
        )
    if not git_says_yes(root, "merge-base", "--is-ancestor", old, new):
        raise Refused(
            "_commit",
            f"{old} does not precede {new} in {root}: N must be an ancestor of N+1 ({CONDITION_4})",
        )
    return old


def _resolve(value: object, root: Path) -> str:
    """The full SHA that `_commit` names, in one of its three forms (R2, Q4)."""
    if not isinstance(value, str):
        raise Refused("_commit", f"{_shown(value)} is not {COMMIT_FORMS} ({CONDITION_4})")
    described = DESCRIBED.fullmatch(value)
    if FULL_SHA.fullmatch(value):
        target = value
    elif TAG.fullmatch(value):
        target = f"refs/tags/{value}"
    elif described:
        target = described["sha"]
    else:
        raise Refused("_commit", f"{_shown(value)} is not {COMMIT_FORMS} ({CONDITION_4})")
    sha = _commit_of(root, target)
    if sha is None:
        raise Refused("_commit", f"{value} is not a commit of {root} ({CONDITION_4})")
    if described:
        tag = _commit_of(root, f"refs/tags/{described['tag']}")
        if tag is None or not git_says_yes(root, "merge-base", "--is-ancestor", tag, sha):
            raise Refused("_commit", f"the tag {described['tag']} does not precede {sha} in {root}")
    return sha


def _commit_of(root: Path, name: str) -> str | None:
    """The full SHA of the commit that `name` designates in `root`, or None."""
    try:
        return run_git(root, "rev-parse", "--verify", "--quiet", f"{name}^{{commit}}")
    except GitFailed:
        return None


def _no_code(root: Path, sha: str, field: str) -> None:
    problems = guards.execution_refusals(root, sha)
    if problems:
        raise Refused(field, problems[0])


def _shown(value: object) -> str:
    return repr(value)[:SHOWN_LIMIT]


# The update, then the checks after it.


def _apply(
    request: UpdateRequest,
    commits: _Commits,
    spec_data: Mapping[str, Any],
    resolution: Resolution,
    catalog: Catalog,
    steps: Steps,
) -> list[str]:
    project = request.project
    data = copier_run.copier_data(spec_data, resolution)
    with steps.step("update"):
        copier_run.update_project(project, request.celian_root, commits.new, data)
    with steps.step("conflicts"):
        conflicts = _conflicts(project, request.celian_root, commits)
    with steps.step("write-lock"):
        stamp = catalog_stamp(request.catalog, catalog)
        _write_lock(project, lock_text(commits.new, spec_data, resolution, stamp))
    return conflicts


def _write_lock(project: Path, text: str) -> None:
    """Write the lock in a temporary file of the project, then put it in place by os.replace.

    os.replace renames over the name: a link found there is replaced, never
    followed (E22-12). A failure leaves the old lock and no temporary file.
    """
    handle, name = tempfile.mkstemp(prefix=f".{LOCK_FILE}.", suffix=".tmp", dir=project)
    temporary = Path(name)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            os.fchmod(stream.fileno(), LOCK_MODE)
            stream.write(text)
        os.replace(temporary, project / LOCK_FILE)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def _conflicts(project: Path, root: Path, commits: _Commits) -> list[str]:
    """One line per file, sorted: in conflict in the index, with markers, rejected, or removed."""
    found: dict[str, str] = {}
    unmerged = run_git(project, "diff", "--name-only", "--diff-filter=U", "-z")
    for path in filter(None, unmerged.split("\0")):
        found[path] = path
    for path in _with_markers(project):
        found.setdefault(path, path)
    for code, path in _status(project, "--untracked-files=all", "--ignored"):
        if path.endswith(REJECTED) and code[1] != "D":
            found.setdefault(path, f"{path}: hunks that Copier could not apply")
    for path in _removed_but_changed(project, root, commits):
        command = f"git restore --source=HEAD -- {shlex.quote(path)}"
        found[path] = f"{path}: {REMOVED}; bring it back with: {command}"
    return [found[path] for path in sorted(found)]


def _with_markers(project: Path) -> Iterator[str]:
    """The files that the update changed and that hold a conflict marker.

    Only the files that Git shows as changed: a committed file of the team
    that holds such a line is no conflict (U24). Ignored files are left out,
    or a `node_modules` would be read whole; Copier's own conflicts are in
    the index whatever their ignore status.
    """
    for code, path in _status(project, "--untracked-files=all"):
        file = project / path
        if "D" in code or file.is_symlink() or not file.is_file():
            continue
        if any(line.startswith(MARKERS) for line in file.read_bytes().splitlines()):
            yield path


def _removed_but_changed(project: Path, root: Path, commits: _Commits) -> list[str]:
    """Files that the update removed and whose content at HEAD differs from their render at N."""
    removed = [path for code, path in _status(project, "--untracked-files=all") if code[1] == "D"]
    if not removed:
        return []
    with tempfile.TemporaryDirectory(prefix="celian-update-") as folder:
        before = Path(folder) / "n"
        copier_run.render(root, before, commits.old, commits.answers)
        return [path for path in removed if _differs(project, path, before / path)]


def _differs(project: Path, path: str, rendered: Path) -> bool:
    if rendered.is_symlink() or not rendered.is_file():
        return True
    at_head = run_git(project, "rev-parse", f"HEAD:{path}")
    at_n = run_git(project, "hash-object", "--no-filters", "--", str(rendered))
    return at_head != at_n


def _status(project: Path, *options: str) -> list[tuple[str, str]]:
    """`git status --porcelain -z`, as (two-letter code, path) pairs.

    With -z, a rename gives the new path, then the old one in a field of its
    own, which is skipped.
    """
    fields = run_git(project, "status", "--porcelain", "-z", *options).split("\0")
    entries: list[tuple[str, str]] = []
    index = 0
    while index < len(fields):
        field = fields[index]
        index += 1
        if len(field) < 4:
            continue
        code, path = field[:2], field[3:]
        entries.append((code, path))
        if code[0] in "RC":
            index += 1
    return entries
