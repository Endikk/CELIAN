"""The golden repo is the render of `golden.yaml` (spec 002, T090; FR-015; SC-004).

The render of the spec of the golden repo equals `golden/saas-b2b/`, byte for
byte, except `.copier-answers.yml` and `celian.lock.yaml`, which depend on the
commit of the blueprint. The test fails and names each file that differs, that
the render lacks, or that the render adds.

The first group proves the comparison on small trees. The second group renders
and compares for real: it stays red until step 12 regenerates the golden repo
(T094), and while the layers `local` and `gcp` are not all in the blueprint.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from golden_compare import DEPENDS_ON_THE_COMMIT, differences, read_tree
from inventory_support import GOLDEN_ROOT, REPO_ROOT, golden_files
from render import CATALOG, EXAMPLES, SCHEMA, rendered, snapshot_of, tree

GOLDEN_SPEC = EXAMPLES / "golden.yaml"
# A literal, not imported from the CLI: the test holds the CLI to it.
CELIAN_URL = "https://github.com/Endikk/CELIAN.git"


def test_equal_trees_have_no_difference() -> None:
    same = {"a.txt": b"1", "dir/b.txt": b"2"}
    assert differences(same, dict(same)) == []


def test_a_changed_file_is_named() -> None:
    assert differences({"a.txt": b"1"}, {"a.txt": b"2"}) == ["differs: a.txt"]


def test_a_missing_file_and_an_extra_file_are_named() -> None:
    lines = differences({"extra.txt": b"1"}, {"gone.txt": b"1"})
    assert lines == ["only in the render: extra.txt", "missing from the render: gone.txt"]


def test_the_two_files_that_depend_on_the_commit_are_not_compared() -> None:
    built = {".copier-answers.yml": b"a", "celian.lock.yaml": b"b", "x": b"1"}
    assert differences(built, {"x": b"1"}) == []
    assert DEPENDS_ON_THE_COMMIT == {".copier-answers.yml", "celian.lock.yaml"}


def test_the_spec_copy_is_compared_like_any_other_file() -> None:
    assert differences({"celian.spec.yaml": b"1"}, {"celian.spec.yaml": b"2"}) == ["differs: celian.spec.yaml"]


@pytest.mark.usefixtures("isolated_environment")
def test_the_render_of_golden_yaml_equals_the_golden_repo() -> None:
    golden = read_tree(REPO_ROOT / GOLDEN_ROOT, golden_files())
    lines = differences(tree(rendered(GOLDEN_SPEC)), golden)
    if lines:
        pytest.fail(f"{len(lines)} file(s) differ between the render and golden/saas-b2b:\n" + "\n".join(lines))


# G6 of research/r2-mise-a-jour.md, Q7 (spec 003, T015; FR-011; D26): the
# answers file names the public address of CELIAN, never a path of the
# machine.


@pytest.mark.usefixtures("isolated_environment")
def test_the_answers_file_points_to_the_public_address_of_celian() -> None:
    project = rendered(GOLDEN_SPEC)
    text = (project / ".copier-answers.yml").read_text(encoding="utf-8")

    assert yaml.safe_load(text)["_src_path"] == CELIAN_URL
    assert str(snapshot_of(project)) not in text
    assert str(snapshot_of(project).resolve()) not in text


@pytest.mark.usefixtures("isolated_environment")
def test_the_answers_file_and_the_lock_carry_the_full_sha_that_was_asked() -> None:
    project = rendered(GOLDEN_SPEC)
    built = tree(project)
    asked = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=snapshot_of(project),
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()

    assert yaml.safe_load(built[".copier-answers.yml"])["_commit"] == asked
    assert yaml.safe_load(built["celian.lock.yaml"])["blueprint_sha"] == asked


# `celian update` accepts the render of the real blueprint (spec 003, T017):
# its answers file, its lock and its spec pass every check before Copier, and
# with N equal to N+1 there is nothing to do.


@pytest.mark.usefixtures("isolated_environment")
def test_update_accepts_the_golden_render_and_has_nothing_to_do(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from celian.update import UpdateRequest, update

    project = rendered(GOLDEN_SPEC)
    copy = tmp_path / "project"
    shutil.copytree(project, copy, symlinks=True)
    subprocess.run(["git", "add", "-A"], cwd=copy, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "generated"], cwd=copy, check=True)
    asked = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=snapshot_of(project),
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    capsys.readouterr()

    code = update(
        UpdateRequest(
            project=copy,
            blueprint_ref=asked,
            celian_root=snapshot_of(project),
            schema=SCHEMA,
            catalog=CATALOG,
        )
    )

    captured = capsys.readouterr()
    assert code == 0, captured.err
    assert captured.out.splitlines()[-1] == f"ok: {copy}: already at {asked}"
