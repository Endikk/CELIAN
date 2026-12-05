"""`celian update` from blueprint N to N+1 (spec 003, T017; FR-008, FR-009; D26; contracts/cli-update.md).

U1 to U28 of specs/003-validation-pipeline/research/r2-mise-a-jour.md, Q7.
The blueprint is the fixture of T009 made a Git repository in tmp_path (N),
with a second commit for N+1. The project is generated at N by `generate`,
then committed. No test reaches the network: Copier reads the public address
of CELIAN from the clone, under the Git context of the CLI.

A refusal is code 2, one `error: <field>: <reason>` line, nothing written and
Copier never called: the tests put a function that counts its calls in place
of `run_update` and `run_copy`.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import threading
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
import yaml
from celian import cli, copier_run, environment
from celian import generate as generate_module
from celian_catalog_testing import REAL_CATALOG
from copier import run_update as real_run_update
from generate_testing import (
    CELIAN_URL,
    FIXTURE,
    FULL_SHA,
    MINI,
    SCHEMA,
    Blueprint,
    CopierSpy,
    git,
    make_blueprint,
    request,
    tree,
)

pytestmark = pytest.mark.usefixtures("isolated_environment")

ANSWERS = ".copier-answers.yml"
LOCK = "celian.lock.yaml"
SPEC = "celian.spec.yaml"
TASKFILE = f"{MINI}/Taskfile.yml"
PIPELINE = f"{MINI}/pipeline.yml"
APP = f"{MINI}/src/app.txt"
TASKFILE_TEXT = (FIXTURE / TASKFILE).read_text(encoding="utf-8")
REMOVED = "removed by the blueprint, changed by the project"


# Builders.


def _commit_all(repo: Path, message: str) -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD")


def _change(blueprint: Blueprint, changes: Mapping[str, str | None], message: str = "next") -> str:
    """Write or remove files of the blueprint, commit, and return the new SHA."""
    for relative, text in changes.items():
        target = blueprint.path / relative
        if text is None:
            target.unlink()
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
    return _commit_all(blueprint.path, message)


def _generated(blueprint: Blueprint, project: Path, sha: str | None = None) -> Path:
    assert generate_module.generate(request(blueprint, project, blueprint_ref=sha or blueprint.sha)) == 0
    _commit_all(project, "generated")
    return project


def _edit(project: Path, relative: str, text: str, message: str = "team") -> None:
    (project / relative).write_text(text, encoding="utf-8")
    _commit_all(project, message)


def _answers(project: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load((project / ANSWERS).read_text(encoding="utf-8"))
    return loaded


def _edit_answers(project: Path, **values: object) -> None:
    answers = _answers(project)
    answers.update(values)
    _edit(project, ANSWERS, yaml.safe_dump(answers, sort_keys=False), "edit the answers")


def _edit_lock(project: Path, sha: object) -> None:
    lock = yaml.safe_load((project / LOCK).read_text(encoding="utf-8"))
    lock["blueprint_sha"] = sha
    _edit(project, LOCK, yaml.safe_dump(lock, sort_keys=False), "edit the lock")


def _lock_sha(project: Path) -> str:
    return str(yaml.safe_load((project / LOCK).read_text(encoding="utf-8"))["blueprint_sha"])


def _update(project: Path, blueprint: Blueprint, ref: str | None, **overrides: object) -> int:
    from celian.update import UpdateRequest, update

    fields: dict[str, object] = {
        "project": project,
        "blueprint_ref": ref,
        "celian_root": blueprint.path,
        "schema": SCHEMA,
        "catalog": REAL_CATALOG,
    }
    fields.update(overrides)
    return update(UpdateRequest(**fields))  # type: ignore[arg-type]


def _state(folder: Path) -> tuple[object, ...]:
    """The files, what Git says of them, and HEAD: what a refusal must leave as it was."""
    if not (folder / ".git").exists():
        return (tree(folder),)
    status = git(folder, "status", "--porcelain", "--ignored", "--untracked-files=all")
    head = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", "HEAD"],
        cwd=folder,
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    return tree(folder), status, head


class _Counter:
    """Stands for a function of Copier that must not run."""

    def __init__(self) -> None:
        self.calls = 0

    def __call__(self, *args: Any, **kwargs: Any) -> None:
        self.calls += 1
        raise AssertionError("Copier was called")


def _no_copier(monkeypatch: pytest.MonkeyPatch) -> _Counter:
    counter = _Counter()
    monkeypatch.setattr(copier_run, "run_update", counter, raising=False)
    monkeypatch.setattr(copier_run, "run_copy", counter)
    return counter


def _refused(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    project: Path,
    blueprint: Blueprint,
    ref: str | None,
    field: str,
    **overrides: object,
) -> str:
    """Run an update that must be refused: code 2, the field named, nothing written, no Copier."""
    capsys.readouterr()
    counter = _no_copier(monkeypatch)
    before = _state(project) if project.is_dir() else None
    code = _update(project, blueprint, ref, **overrides)
    err = capsys.readouterr().err
    assert code == 2, err
    assert "Traceback" not in err
    errors = [line for line in err.splitlines() if line.startswith("error: ")]
    assert errors, err
    assert errors[0].startswith(f"error: {field}: "), err
    assert counter.calls == 0
    if before is not None:
        assert _state(project) == before
    return err


@pytest.fixture
def blueprint(tmp_path: Path) -> Blueprint:
    return make_blueprint(tmp_path)


@pytest.fixture
def project(blueprint: Blueprint, tmp_path: Path) -> Path:
    return _generated(blueprint, tmp_path / "project")


@pytest.fixture
def next_sha(blueprint: Blueprint, project: Path) -> str:
    """N+1: a new task in the Taskfile, a file that the project has not touched."""
    return _change(blueprint, {TASKFILE: TASKFILE_TEXT + "  bye:\n    cmds:\n      - echo bye\n"})


# Refusals before Copier: the environment and the repository (U1 to U4).


def test_a_tool_below_its_floor_is_refused(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any, monkeypatch: Any
) -> None:
    real = environment._metadata_version
    monkeypatch.setattr(
        environment, "_metadata_version", lambda name: "9.18.0" if name == "copier" else real(name)
    )

    err = _refused(capsys, monkeypatch, project, blueprint, next_sha, "environment")

    assert "Copier 9.18.0 is below the minimum" in err


def test_u1_a_changed_tracked_file_is_refused(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any, monkeypatch: Any
) -> None:
    (project / "pipeline.yml").write_text("changed\n", encoding="utf-8")

    err = _refused(capsys, monkeypatch, project, blueprint, next_sha, "working tree")

    assert "pipeline.yml" in err


def test_u1_a_staged_file_is_refused(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any, monkeypatch: Any
) -> None:
    (project / "pipeline.yml").write_text("changed\n", encoding="utf-8")
    git(project, "add", "pipeline.yml")

    _refused(capsys, monkeypatch, project, blueprint, next_sha, "working tree")


def test_u2_an_untracked_file_is_refused(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any, monkeypatch: Any
) -> None:
    (project / "new.txt").write_text("new\n", encoding="utf-8")

    err = _refused(capsys, monkeypatch, project, blueprint, next_sha, "working tree")

    assert "new.txt" in err


def test_u3_a_project_without_a_commit_is_refused(
    blueprint: Blueprint, tmp_path: Path, capsys: Any, monkeypatch: Any
) -> None:
    project = tmp_path / "fresh"
    assert generate_module.generate(request(blueprint, project)) == 0

    err = _refused(capsys, monkeypatch, project, blueprint, blueprint.sha, str(project))

    assert "commit" in err


def test_u4_a_folder_inside_the_project_is_refused(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any, monkeypatch: Any
) -> None:
    inside = project / "local"
    before = _state(project)

    err = _refused(capsys, monkeypatch, inside, blueprint, next_sha, str(inside))

    assert "root" in err
    assert _state(project) == before


def test_u4_a_folder_outside_any_repository_is_refused(
    blueprint: Blueprint, tmp_path: Path, capsys: Any, monkeypatch: Any
) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()

    _refused(capsys, monkeypatch, plain, blueprint, blueprint.sha, str(plain))


def test_a_folder_that_does_not_exist_is_refused(
    blueprint: Blueprint, tmp_path: Path, capsys: Any, monkeypatch: Any
) -> None:
    missing = tmp_path / "missing"

    _refused(capsys, monkeypatch, missing, blueprint, blueprint.sha, str(missing))

    assert not missing.exists()


# The answers file (U5 to U9).


def test_u5_a_missing_answers_file_is_refused(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any, monkeypatch: Any
) -> None:
    (project / ANSWERS).unlink()
    _commit_all(project, "remove the answers")

    _refused(capsys, monkeypatch, project, blueprint, next_sha, ANSWERS)


@pytest.mark.parametrize(
    "extra",
    [
        "one: &shared x\ntwo: *shared\n",
        "one: !custom x\n",
        "_commit: 0000000000000000000000000000000000000000\n",
    ],
    ids=["anchor-and-alias", "tag", "duplicate-key"],
)
def test_u6_an_answers_file_that_the_strict_loader_refuses_is_refused(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any, monkeypatch: Any, extra: str
) -> None:
    text = (project / ANSWERS).read_text(encoding="utf-8")
    _edit(project, ANSWERS, text + extra)

    _refused(capsys, monkeypatch, project, blueprint, next_sha, ANSWERS)


def test_an_answers_file_that_is_not_a_mapping_is_refused(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any, monkeypatch: Any
) -> None:
    _edit(project, ANSWERS, "- a\n- b\n")

    _refused(capsys, monkeypatch, project, blueprint, next_sha, ANSWERS)


def test_u7_a_source_that_is_the_path_of_the_clone_is_refused(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any, monkeypatch: Any
) -> None:
    _edit_answers(project, _src_path=str(blueprint.path))

    _refused(capsys, monkeypatch, project, blueprint, next_sha, "_src_path")


def test_u8_a_source_that_is_another_local_repository_is_refused(
    project: Path, blueprint: Blueprint, next_sha: str, tmp_path: Path, capsys: Any, monkeypatch: Any
) -> None:
    other = make_blueprint(tmp_path, "other", extra_files={"other.txt": "other\n"})
    _edit_answers(project, _src_path=str(other.path))

    _refused(capsys, monkeypatch, project, blueprint, next_sha, "_src_path")


@pytest.mark.parametrize(
    "source",
    [
        "https://github.com/someone/CELIAN.git",
        "gh:Endikk/CELIAN",
        "https://github.com/Endikk/CELIAN.git/",
        "https://github.com/Endikk/CELIAN",
        "git@github.com:Endikk/CELIAN.git",
        "--upload-pack=touch /tmp/x",
        42,
        ["https://github.com/Endikk/CELIAN.git"],
        None,
    ],
    ids=["other-owner", "gh-short", "final-slash", "no-suffix", "ssh", "option", "int", "list", "null"],
)
def test_u9_a_source_other_than_the_public_address_is_refused(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any, monkeypatch: Any, source: object
) -> None:
    _edit_answers(project, _src_path=source)

    _refused(capsys, monkeypatch, project, blueprint, next_sha, "_src_path")


# `_commit`, the lock and N+1 (U10 to U15).


@pytest.mark.parametrize(
    "commit",
    ["HEAD", "main", "--upload-pack=x", "abc\ndef", "short", "upper", "v1.2", "v1.2.3-1-gabc1234", 12],
    ids=["head", "branch", "option", "newline", "abbreviated", "upper", "tag-v1.2", "describe-short", "int"],
)
def test_u10_a_commit_outside_the_grammar_is_refused(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any, monkeypatch: Any, commit: object
) -> None:
    value = {"short": blueprint.sha[:7], "upper": blueprint.sha.upper()}.get(str(commit), commit)
    _edit_answers(project, _commit=value)

    _refused(capsys, monkeypatch, project, blueprint, next_sha, "_commit")


def test_u11_a_well_formed_commit_unknown_to_the_clone_is_refused(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any, monkeypatch: Any
) -> None:
    unknown = "1234567890abcdef1234567890abcdef12345678"
    _edit_answers(project, _commit=unknown)
    _edit_lock(project, unknown)

    _refused(capsys, monkeypatch, project, blueprint, next_sha, "_commit")


def test_u12_a_commit_that_differs_from_the_lock_is_refused_and_names_both_files(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any, monkeypatch: Any
) -> None:
    _edit_lock(project, next_sha)

    err = _refused(capsys, monkeypatch, project, blueprint, next_sha, "_commit")

    assert ANSWERS in err and LOCK in err


def test_u13_a_commit_that_does_not_precede_n_plus_1_is_refused(
    blueprint: Blueprint, tmp_path: Path, capsys: Any, monkeypatch: Any
) -> None:
    git(blueprint.path, "checkout", "-q", "-b", "side")
    side = _change(blueprint, {f"{MINI}/side.txt": "side\n"}, "side")
    git(blueprint.path, "checkout", "-q", "main")
    after = _change(blueprint, {f"{MINI}/main.txt": "main\n"}, "main")
    project = _generated(blueprint, tmp_path / "project", side)

    err = _refused(capsys, monkeypatch, project, blueprint, after, "_commit")

    assert "precede" in err


def test_u14_n_that_runs_code_is_refused(
    blueprint: Blueprint, project: Path, capsys: Any, monkeypatch: Any
) -> None:
    config = (blueprint.path / "copier.yml").read_text(encoding="utf-8")
    with_tasks = _change(blueprint, {"copier.yml": config + "\n_tasks:\n  - echo\n"}, "tasks")
    clean = _change(blueprint, {"copier.yml": config}, "no tasks")
    _edit_answers(project, _commit=with_tasks)
    _edit_lock(project, with_tasks)

    err = _refused(capsys, monkeypatch, project, blueprint, clean, "_commit")

    assert "ADR-002, condition 6" in err


def test_n_plus_1_that_runs_code_is_refused(
    blueprint: Blueprint, project: Path, capsys: Any, monkeypatch: Any
) -> None:
    config = (blueprint.path / "copier.yml").read_text(encoding="utf-8")
    with_tasks = _change(blueprint, {"copier.yml": config + "\n_tasks:\n  - echo\n"}, "tasks")

    err = _refused(capsys, monkeypatch, project, blueprint, with_tasks, "--blueprint-ref")

    assert "ADR-002, condition 6" in err


@pytest.mark.parametrize("which", ["abbreviated", "unknown", "branch"])
def test_u15_a_blueprint_ref_that_is_not_a_full_sha_of_the_clone_is_refused(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any, monkeypatch: Any, which: str
) -> None:
    ref = {
        "abbreviated": next_sha[:7],
        "unknown": "1234567890abcdef1234567890abcdef12345678",
        "branch": "main",
    }[which]

    _refused(capsys, monkeypatch, project, blueprint, ref, "--blueprint-ref")


def test_a_missing_lock_is_refused(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any, monkeypatch: Any
) -> None:
    (project / LOCK).unlink()
    _commit_all(project, "remove the lock")

    _refused(capsys, monkeypatch, project, blueprint, next_sha, LOCK)


@pytest.mark.parametrize("value", ["abc", 12, None], ids=["short", "int", "null"])
def test_a_lock_without_a_full_sha_is_refused(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any, monkeypatch: Any, value: object
) -> None:
    _edit_lock(project, value)

    _refused(capsys, monkeypatch, project, blueprint, next_sha, LOCK)


# The files that update reads back, when they are not regular files (E22-12, T040).

TARGET_TEXT = "content-of-the-target-e22-12"
# What each file quoted from a target outside the project before T040: the
# `_src_path` or the `blueprint_sha` of its refusal, the YAML error of the spec.
LEAKING_TARGETS = {
    ANSWERS: f"_src_path: {TARGET_TEXT}\n",
    LOCK: f"blueprint_sha: {TARGET_TEXT}\n",
    SPEC: f"{TARGET_TEXT}: [\n",
}


def _not_regular(project: Path, name: str, kind: str, outside: Path) -> None:
    """Put at `name` a file that is not a regular file, committed, so that the tree is clean."""
    path = project / name
    text = path.read_text(encoding="utf-8")
    path.unlink()
    if kind == "link-inside":
        kept = project / "kept" / name
        kept.parent.mkdir()
        kept.write_text(text, encoding="utf-8")
        path.symlink_to(Path("kept") / name)
    elif kind == "link-outside":
        outside.write_text(LEAKING_TARGETS[name], encoding="utf-8")
        path.symlink_to(outside)
    elif kind == "directory":
        path.mkdir()
        (path / "kept.txt").write_text(text, encoding="utf-8")
    _commit_all(project, f"{name} as {kind}")
    if kind == "fifo":
        # Git neither tracks nor lists a FIFO: the tree stays clean.
        os.mkfifo(path)


@contextmanager
def _end_of_file_for(fifo: Path | None) -> Iterator[None]:
    """Give an end of file to the first reader of a FIFO, so that a read cannot hang the test.

    A thread opens the FIFO to write, which waits for a reader, then closes it
    at once. When nothing read it, a reader opened without waiting frees the
    thread.
    """
    if fifo is None:
        yield
        return
    writer = threading.Thread(target=lambda: os.close(os.open(fifo, os.O_WRONLY)), daemon=True)
    writer.start()
    try:
        yield
    finally:
        reader = os.open(fifo, os.O_RDONLY | os.O_NONBLOCK)
        writer.join()
        os.close(reader)


@pytest.mark.parametrize("kind", ["link-inside", "link-outside", "directory", "fifo"])
@pytest.mark.parametrize("name", [ANSWERS, LOCK, SPEC])
def test_a_file_read_back_that_is_not_a_regular_file_is_refused_unread(
    project: Path,
    blueprint: Blueprint,
    next_sha: str,
    tmp_path: Path,
    capsys: Any,
    monkeypatch: Any,
    name: str,
    kind: str,
) -> None:
    outside = tmp_path / "outside" / name
    outside.parent.mkdir()
    _not_regular(project, name, kind, outside)
    target_before = outside.read_bytes() if outside.exists() else None

    with _end_of_file_for(project / name if kind == "fifo" else None):
        err = _refused(capsys, monkeypatch, project, blueprint, next_sha, name)

    assert f"error: {name}: not a regular file" in err
    assert TARGET_TEXT not in err
    if target_before is not None:
        assert outside.read_bytes() == target_before


# The spec, and nothing to do (U16, U17).


def test_u16_a_spec_refused_at_n_plus_1_is_code_1_and_writes_nothing(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any, monkeypatch: Any
) -> None:
    _edit(project, SPEC, "schema_version: 1\ntargets: [aws]\n")
    counter = _no_copier(monkeypatch)
    before = _state(project)
    capsys.readouterr()

    code = _update(project, blueprint, next_sha)

    assert code == 1
    assert capsys.readouterr().err.startswith("error: ")
    assert counter.calls == 0
    assert _state(project) == before


def test_u17_n_equal_to_n_plus_1_is_code_0_without_copier(
    project: Path, blueprint: Blueprint, capsys: Any, monkeypatch: Any
) -> None:
    counter = _no_copier(monkeypatch)
    before = _state(project)
    capsys.readouterr()

    code = _update(project, blueprint, blueprint.sha)

    assert code == 0
    assert capsys.readouterr().out.splitlines()[-1] == f"ok: {project}: already at {blueprint.sha}"
    assert counter.calls == 0
    assert _state(project) == before


# The update itself (U18 to U25).


def test_u18_a_change_of_n_plus_1_reaches_an_untouched_file(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any
) -> None:
    capsys.readouterr()

    code = _update(project, blueprint, next_sha)

    captured = capsys.readouterr()
    assert code == 0, captured.err
    assert (project / "Taskfile.yml").read_text(encoding="utf-8").endswith("      - echo bye\n")
    answers = _answers(project)
    assert answers["_commit"] == next_sha
    assert answers["_src_path"] == CELIAN_URL
    assert _lock_sha(project) == next_sha
    assert captured.out.splitlines()[-1] == f"ok: {project}: {blueprint.sha} -> {next_sha}"
    assert "conflict: " not in captured.err


def test_u19_a_change_of_the_project_that_n_plus_1_does_not_touch_is_kept(
    project: Path, blueprint: Blueprint, next_sha: str
) -> None:
    team = (project / "pipeline.yml").read_text(encoding="utf-8") + "# kept by the team\n"
    _edit(project, "pipeline.yml", team)

    assert _update(project, blueprint, next_sha) == 0

    assert (project / "pipeline.yml").read_text(encoding="utf-8") == team


def test_u20_a_file_of_skip_if_exists_keeps_the_project_version_without_conflict(
    project: Path, blueprint: Blueprint, capsys: Any
) -> None:
    _edit(project, "src/app.txt", "the code of the team\n")
    after = _change(blueprint, {APP: "the blueprint changed this\n"})
    capsys.readouterr()

    code = _update(project, blueprint, after)

    assert code == 0
    assert (project / "src" / "app.txt").read_text(encoding="utf-8") == "the code of the team\n"
    assert "conflict: " not in capsys.readouterr().err


class _ReturnWatch:
    """Calls the real `run_update`, then records how it ended and what Git and the tree show."""

    def __init__(self, project: Path, after: Callable[[Path], None] | None = None) -> None:
        self.project = project
        self.after = after
        self.returned = False
        self.unmerged: list[str] = []
        self.present: set[str] = set()

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        worker = real_run_update(*args, **kwargs)
        self.returned = True
        self.unmerged = git(self.project, "diff", "--name-only", "--diff-filter=U").splitlines()
        self.present = set(tree(self.project))
        if self.after is not None:
            self.after(self.project)
        return worker


def test_u21_the_same_line_changed_on_both_sides_is_code_3_and_names_the_file_once(
    project: Path, blueprint: Blueprint, capsys: Any, monkeypatch: Any
) -> None:
    rest = TASKFILE_TEXT.split("\n", 1)[1]
    _edit(project, "Taskfile.yml", 'version: "3" # team\n' + rest)
    after = _change(blueprint, {TASKFILE: 'version: "3" # blueprint\n' + rest})
    watch = _ReturnWatch(project)
    monkeypatch.setattr(copier_run, "run_update", watch, raising=False)
    capsys.readouterr()

    code = _update(project, blueprint, after)

    err = capsys.readouterr().err
    assert code == 3, err
    assert watch.returned
    assert [line for line in err.splitlines() if line.startswith("conflict: ")] == [
        "conflict: Taskfile.yml"
    ]
    assert git(project, "diff", "--name-only", "--diff-filter=U").splitlines() == ["Taskfile.yml"]
    text = (project / "Taskfile.yml").read_text(encoding="utf-8")
    assert re.search(r"^<<<<<<< ", text, re.MULTILINE)
    assert re.search(r"^>>>>>>> ", text, re.MULTILINE)
    assert _lock_sha(project) == after
    assert _answers(project)["_commit"] == after


def test_u22_a_file_removed_by_n_plus_1_and_changed_by_the_project_is_a_conflict(
    project: Path, blueprint: Blueprint, capsys: Any, monkeypatch: Any
) -> None:
    team = (project / "pipeline.yml").read_text(encoding="utf-8") + "# the team needs this\n"
    _edit(project, "pipeline.yml", team)
    after = _change(blueprint, {PIPELINE: None})
    watch = _ReturnWatch(project)
    monkeypatch.setattr(copier_run, "run_update", watch, raising=False)
    capsys.readouterr()

    code = _update(project, blueprint, after)

    err = capsys.readouterr().err
    # What Copier leaves alone tells nothing: the file is gone, no index entry
    # in conflict, no marker, no .rej (_remove_old_files, R2, Q2).
    assert watch.returned
    assert "pipeline.yml" not in watch.present
    assert watch.unmerged == []
    assert not [name for name in watch.present if name.endswith(".rej")]
    # The CLI says it, with the command that brings the file back.
    assert code == 3, err
    assert f"conflict: pipeline.yml: {REMOVED}" in err
    assert "git restore --source=HEAD -- pipeline.yml" in err
    git(project, "restore", "--source=HEAD", "--", "pipeline.yml")
    assert (project / "pipeline.yml").read_text(encoding="utf-8") == team


def test_u23_a_file_removed_by_n_plus_1_that_the_project_left_alone_is_removed(
    project: Path, blueprint: Blueprint, capsys: Any
) -> None:
    after = _change(blueprint, {PIPELINE: None})
    capsys.readouterr()

    code = _update(project, blueprint, after)

    assert code == 0, capsys.readouterr().err
    assert not (project / "pipeline.yml").exists()


def test_u24_a_committed_file_with_a_marker_line_that_the_update_leaves_is_no_conflict(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any
) -> None:
    _edit(project, "notes.md", "<<<<<<< a line of the team, not a conflict\n")
    capsys.readouterr()

    code = _update(project, blueprint, next_sha)

    assert code == 0
    assert "conflict: " not in capsys.readouterr().err


def test_u25_a_rej_file_left_behind_is_a_conflict_even_when_ignored(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any, monkeypatch: Any
) -> None:
    _edit(project, ".gitignore", "*.rej\n")

    def leave_a_rej(root: Path) -> None:
        (root / "pipeline.yml.rej").write_text("@@ -1 +1 @@\n", encoding="utf-8")

    monkeypatch.setattr(copier_run, "run_update", _ReturnWatch(project, leave_a_rej), raising=False)
    capsys.readouterr()

    code = _update(project, blueprint, next_sha)

    assert code == 3
    assert "conflict: pipeline.yml.rej" in capsys.readouterr().err


def test_the_lock_is_written_through_a_temporary_file_of_the_project_then_os_replace(
    project: Path, blueprint: Blueprint, next_sha: str, tmp_path: Path, capsys: Any, monkeypatch: Any
) -> None:
    lock = project / LOCK
    outside = tmp_path / "outside-lock.yaml"
    outside_text = lock.read_text(encoding="utf-8")
    outside.write_text(outside_text, encoding="utf-8")

    def link_the_lock(root: Path) -> None:
        # After the checks: a link at the name of the lock (E22-12).
        (root / LOCK).unlink()
        (root / LOCK).symlink_to(outside)

    monkeypatch.setattr(copier_run, "run_update", _ReturnWatch(project, link_the_lock), raising=False)
    replaced: list[tuple[Path, Path]] = []
    real_replace = os.replace

    def replace(source: Any, destination: Any, *args: Any, **kwargs: Any) -> None:
        replaced.append((Path(source), Path(destination)))
        real_replace(source, destination, *args, **kwargs)

    monkeypatch.setattr(os, "replace", replace)
    capsys.readouterr()

    code = _update(project, blueprint, next_sha)

    assert code == 0, capsys.readouterr().err
    assert not lock.is_symlink()
    assert lock.is_file()
    assert _lock_sha(project) == next_sha
    assert outside.read_text(encoding="utf-8") == outside_text
    into_lock = [source for source, destination in replaced if destination == lock]
    assert len(into_lock) == 1 and into_lock[0].parent == project
    status = git(project, "status", "--porcelain", "--untracked-files=all").splitlines()
    assert [line for line in status if line.startswith("??")] == []


# The call to Copier (U26, U27).


def test_u26_copier_is_called_with_the_arguments_and_the_context_of_the_contract(
    project: Path, blueprint: Blueprint, next_sha: str, tmp_path: Path, monkeypatch: Any
) -> None:
    host = tmp_path / "host-with-trust.yml"
    host.write_text("trust:\n  - file:///\n", encoding="utf-8")
    monkeypatch.setenv("COPIER_SETTINGS_PATH", str(host))
    spy = CopierSpy(real_run_update, blueprint.path, tmp_path)
    monkeypatch.setattr(copier_run, "run_update", spy, raising=False)

    assert _update(project, blueprint, next_sha) == 0

    call = spy.calls[0]
    assert Path(call.args[0] if call.args else call.kwargs["dst_path"]).resolve() == project.resolve()
    expected = {"unsafe": False, "overwrite": True, "defaults": True, "conflict": "inline", "quiet": True}
    assert {key: call.kwargs.get(key) for key in expected} == expected
    assert FULL_SHA.fullmatch(call.kwargs["vcs_ref"]) and call.kwargs["vcs_ref"] == next_sha
    assert "trust" not in call.kwargs and "settings" not in call.kwargs
    assert call.kwargs["data"]["project_name"] == "saas-b2b"
    assert call.settings_text is not None and "trust" not in call.settings_text
    assert call.git.process.get("COPIER_SETTINGS_PATH") != str(host)
    assert call.git.settings["protocol.allow"] == "never"
    assert call.git.settings["insteadOf"] == CELIAN_URL


def test_an_inherited_git_dir_reaches_neither_copier_nor_dunamai(
    project: Path, blueprint: Blueprint, next_sha: str, tmp_path: Path, monkeypatch: Any
) -> None:
    from plumbum import local

    decoy = make_blueprint(tmp_path, "decoy", extra_files={"decoy.txt": "decoy\n"})
    spy = CopierSpy(real_run_update, blueprint.path, tmp_path)
    monkeypatch.setattr(copier_run, "run_update", spy, raising=False)
    for name, value in {"GIT_DIR": str(decoy.path / ".git"), "GIT_WORK_TREE": str(decoy.path)}.items():
        monkeypatch.setenv(name, value)
        local.env[name] = value

    code = _update(project, blueprint, next_sha)

    assert code == 0
    seen = spy.calls[0].git
    leaked = [name for name in ("GIT_DIR", "GIT_WORK_TREE") if name in seen.plumbum or name in seen.process]
    assert leaked == []
    assert _answers(project)["_commit"] == next_sha


def test_u27_a_failure_of_copier_is_code_2_on_one_line_that_points_at_git_status(
    project: Path, blueprint: Blueprint, next_sha: str, capsys: Any, monkeypatch: Any
) -> None:
    def fails(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("the update broke\nhalfway")

    monkeypatch.setattr(copier_run, "run_update", fails, raising=False)
    capsys.readouterr()

    code = _update(project, blueprint, next_sha)

    err = capsys.readouterr().err
    assert code == 2
    assert "Traceback" not in err
    # The other lines of the error stream are the warnings of the open fields, as in generate.
    lines = [line for line in err.splitlines() if not line.startswith("warning: ")]
    assert len(lines) == 1 and lines[0].startswith("error: ")
    assert "the update broke halfway" in lines[0]
    assert "git status" in lines[0]


# `_commit` with a tag of release-please.


def test_a_project_generated_on_a_tag_updates_and_names_the_tag_and_the_full_sha(
    blueprint: Blueprint, tmp_path: Path, capsys: Any
) -> None:
    git(blueprint.path, "tag", "v0.1.0")
    project = _generated(blueprint, tmp_path / "project")
    assert _answers(project)["_commit"] == "v0.1.0"
    after = _change(blueprint, {TASKFILE: TASKFILE_TEXT + "# next\n"})
    capsys.readouterr()

    code = _update(project, blueprint, after)

    assert code == 0, capsys.readouterr().err
    assert _answers(project)["_commit"] == f"v0.1.0-1-g{after}"
    assert _lock_sha(project) == after


def test_a_commit_that_names_a_tag_after_its_commit_is_refused(
    blueprint: Blueprint, tmp_path: Path, capsys: Any, monkeypatch: Any
) -> None:
    project = _generated(blueprint, tmp_path / "project")
    after = _change(blueprint, {TASKFILE: TASKFILE_TEXT + "# next\n"})
    git(blueprint.path, "tag", "v0.2.0", after)
    _edit_answers(project, _commit=f"v0.2.0-1-g{blueprint.sha}")

    _refused(capsys, monkeypatch, project, blueprint, after, "_commit")


# The command line (U28).


def test_u28_the_command_line_updates_with_its_options(
    project: Path, blueprint: Blueprint, next_sha: str, monkeypatch: Any
) -> None:
    monkeypatch.setattr(cli, "DEFAULT_BLUEPRINT", blueprint.path)

    code = cli.main(
        ["update", str(project), "--blueprint-ref", next_sha]
        + ["--schema", str(SCHEMA), "--catalog", str(REAL_CATALOG)]
    )

    assert code == 0
    assert _lock_sha(project) == next_sha


def test_u28_the_default_blueprint_ref_is_the_head_of_the_celian_repository(
    project: Path, blueprint: Blueprint, next_sha: str, monkeypatch: Any
) -> None:
    monkeypatch.setattr(cli, "DEFAULT_BLUEPRINT", blueprint.path)
    monkeypatch.setattr(cli, "DEFAULT_CATALOG", REAL_CATALOG)

    assert cli.main(["update", str(project)]) == 0

    assert _answers(project)["_commit"] == next_sha


def test_u28_update_without_a_folder_is_a_usage_error(capsys: Any) -> None:
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["update"])

    assert excinfo.value.code == 2
    assert "the following arguments are required: project" in capsys.readouterr().err


def test_u28_the_command_line_has_no_trust_option(project: Path, capsys: Any) -> None:
    capsys.readouterr()
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["update", str(project), "--trust"])

    assert excinfo.value.code == 2
    assert "unrecognized arguments: --trust" in capsys.readouterr().err


# The state of `celian check` after an update (spec 004, decision of the DSI of
# 2026-12-05, E33-18): a written update gives check a new tree of reference and
# a count back at zero; any other code leaves .git/celian/ as it was.

CHECK_STATE = Path(".git") / "celian"
OLD_TREE = "f" * 40


def _seed_check_state(project: Path) -> None:
    folder = project / CHECK_STATE
    (folder / "base-tree").write_text(OLD_TREE + "\n", encoding="utf-8")
    (folder / "attempts").write_text("3\n", encoding="utf-8")
    (folder / "checks-left.json").write_text(
        '{"tree": null, "ignored": [".env.cache"]}\n', encoding="utf-8"
    )


def _check_state(project: Path) -> dict[str, bytes]:
    folder = project / CHECK_STATE
    return {path.name: path.read_bytes() for path in sorted(folder.iterdir()) if path.is_file()}


def _recorded_tree(project: Path) -> str:
    return (project / CHECK_STATE / "base-tree").read_text(encoding="utf-8").strip()


def test_a_written_update_gives_check_a_new_tree_and_a_count_at_zero(
    project: Path, blueprint: Blueprint, next_sha: str
) -> None:
    _seed_check_state(project)

    assert _update(project, blueprint, next_sha) == 0

    recorded = _recorded_tree(project)
    assert recorded != OLD_TREE
    assert git(project, "diff", "--name-only", recorded) == ""
    assert set(git(project, "ls-tree", "-r", "--name-only", recorded).splitlines()) == set(
        git(project, "ls-files").splitlines()
    )
    assert (project / CHECK_STATE / "attempts").read_text(encoding="utf-8") == "0\n"
    left = json.loads((project / CHECK_STATE / "checks-left.json").read_text(encoding="utf-8"))
    assert left == {"tree": None, "ignored": []}


def test_the_update_for_check_leaves_the_index_of_the_team_alone(
    project: Path, blueprint: Blueprint, next_sha: str
) -> None:
    assert _update(project, blueprint, next_sha) == 0

    assert git(project, "diff", "--cached", "--name-only") == ""
    assert "Taskfile.yml" in git(project, "diff", "--name-only").splitlines()


def test_already_at_n_plus_1_gives_check_the_tree_of_head(
    project: Path, blueprint: Blueprint
) -> None:
    _seed_check_state(project)

    assert _update(project, blueprint, blueprint.sha) == 0

    assert _recorded_tree(project) == git(project, "rev-parse", "HEAD^{tree}")
    assert (project / CHECK_STATE / "attempts").read_text(encoding="utf-8") == "0\n"


@pytest.mark.parametrize(("case", "expected"), [("refused-spec", 1), ("dirty", 2), ("conflict", 3)])
def test_an_update_that_is_not_code_0_leaves_the_state_of_check_alone(
    project: Path, blueprint: Blueprint, next_sha: str, case: str, expected: int
) -> None:
    ref = next_sha
    if case == "refused-spec":
        _edit(project, SPEC, "schema_version: 1\ntargets: [aws]\n")
    if case == "conflict":
        rest = TASKFILE_TEXT.split("\n", 1)[1]
        _edit(project, "Taskfile.yml", 'version: "3" # team\n' + rest)
        ref = _change(blueprint, {TASKFILE: 'version: "3" # blueprint\n' + rest})
    _seed_check_state(project)
    if case == "dirty":
        (project / "stray.txt").write_text("not committed\n", encoding="utf-8")
    before = _check_state(project)

    assert _update(project, blueprint, ref) == expected

    assert _check_state(project) == before
