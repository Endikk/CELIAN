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

import subprocess
from pathlib import Path

import pytest
import yaml
from golden_compare import DEPENDS_ON_THE_COMMIT, differences, read_tree
from inventory_support import GOLDEN_ROOT, REPO_ROOT, golden_files
from render import EXAMPLES, rendered, tree

GOLDEN_SPEC = EXAMPLES / "golden.yaml"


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


@pytest.mark.usefixtures("isolated_environment")
def test_the_answers_file_points_to_a_blueprint_of_celian() -> None:
    answers = yaml.safe_load(tree(rendered(GOLDEN_SPEC))[".copier-answers.yml"])
    source = Path(answers["_src_path"])
    assert (source / "copier.yml").is_file()
    assert (source / "blueprints" / "saas-b2b").is_dir()


@pytest.mark.usefixtures("isolated_environment")
def test_the_lock_carries_the_sha_that_was_asked() -> None:
    built = tree(rendered(GOLDEN_SPEC))
    source = yaml.safe_load(built[".copier-answers.yml"])["_src_path"]
    asked = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=source, check=True, capture_output=True, text=True
    ).stdout.strip()
    assert yaml.safe_load(built["celian.lock.yaml"])["blueprint_sha"] == asked
