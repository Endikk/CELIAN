"""`celian generate` on the fixture blueprint of T009 (spec 002, T056, T060, T061; FR-011, FR-019; SC-003; US-004; ENF-06).

The blueprint is a Git repository made from tests/blueprint/trial/fixture. The
spec is the golden one and resolves against the real catalog.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest
import yaml
from celian import cli
from celian import generate as generate_module
from celian.resolve import resolve
from celian.catalog import load_catalog
from celian.neutral import neutral_owner
from celian.strict_yaml import load_spec
from celian_catalog_testing import REAL_CATALOG
from generate_testing import (
    GOLDEN_SPEC,
    MINI,
    Blueprint,
    git,
    make_blueprint,
    request,
    tree,
)

pytestmark = pytest.mark.usefixtures("isolated_environment")

STEP_LINE = re.compile(r"^step (?P<name>[a-z-]+): (?P<seconds>\d+\.\d{3}) s$")
OPEN_FIELDS_TEMPLATE = (
    "{% for f in open_fields %}{{ f.brick }} {{ f.target }} {{ f.field }} {{ f.owner }}\n"
    "{% endfor %}"
)
WIRING = {f"{MINI}/open_fields.txt.jinja": OPEN_FIELDS_TEMPLATE}


@pytest.fixture
def blueprint(tmp_path: Path) -> Blueprint:
    return make_blueprint(tmp_path)


def _generate(blueprint: Blueprint, destination: Path, **overrides: object) -> int:
    return generate_module.generate(request(blueprint, destination, **overrides))


def test_two_generations_give_two_identical_trees(
    blueprint: Blueprint, tmp_path: Path
) -> None:
    assert _generate(blueprint, tmp_path / "one") == 0
    assert _generate(blueprint, tmp_path / "two") == 0

    first, second = tree(tmp_path / "one"), tree(tmp_path / "two")
    assert first
    assert first == second


def test_the_render_comes_from_the_blueprint_and_the_spec(
    blueprint: Blueprint, tmp_path: Path
) -> None:
    assert _generate(blueprint, tmp_path / "out") == 0

    out = tmp_path / "out"
    assert (out / "README.md").read_text(encoding="utf-8").startswith("# saas-b2b")
    assert (out / "local").is_dir() and (out / "gcp").is_dir()
    spec = load_spec(GOLDEN_SPEC, "golden").data
    bricks = {
        (one.brick, one.target): one
        for one in resolve(spec, load_catalog(REAL_CATALOG), "golden").bricks
    }
    local, hosted = bricks[("database", "local")], bricks[("database", "gcp")]
    assert (out / "resolved.txt").read_text(encoding="utf-8") == (
        f"{local.service} {hosted.service} @Endikk\n"
    )


def test_a_destination_that_is_not_empty_is_refused_and_left_alone(
    blueprint: Blueprint, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out"
    out.mkdir()
    (out / "mine.txt").write_text("keep\n", encoding="utf-8")

    code = _generate(blueprint, out)

    assert code == 2
    assert "not empty" in capsys.readouterr().err
    assert tree(out) == {"mine.txt": b"keep\n"}


def test_an_empty_destination_is_filled(blueprint: Blueprint, tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()

    assert _generate(blueprint, out) == 0

    assert (out / "README.md").is_file()


def test_the_folder_of_the_answer_files_is_never_a_destination(
    blueprint: Blueprint, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`celian answers --pending` keeps that folder empty beside the answers file (S40-1).

    Empty, it would pass for a destination, and the next answer of an
    interview would land in the root of the project.
    """
    out = tmp_path / ".celian-answer-files"
    out.mkdir(mode=0o700)

    code = _generate(blueprint, out)

    assert code == 2
    assert "answers" in capsys.readouterr().err
    assert tree(out) == {}


def test_a_destination_that_is_a_file_is_refused(
    blueprint: Blueprint, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out"
    out.write_text("x\n", encoding="utf-8")

    assert _generate(blueprint, out) == 2
    assert "not a directory" in capsys.readouterr().err


def test_an_invalid_spec_creates_nothing(
    blueprint: Blueprint, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text("schema_version: 1\ntargets: [aws]\n", encoding="utf-8")
    before = sorted(path.name for path in tmp_path.iterdir())

    code = _generate(blueprint, tmp_path / "out", spec=bad)

    assert code == 1
    assert capsys.readouterr().err.startswith("error: ")
    assert sorted(path.name for path in tmp_path.iterdir()) == before


def test_a_failure_while_rendering_leaves_the_destination_untouched(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    broken = make_blueprint(tmp_path, extra_files={f"{MINI}/zz.txt.jinja": "{{ 1 / 0 }}\n"})
    missing = tmp_path / "missing"
    empty = tmp_path / "empty"
    empty.mkdir()
    before = sorted(path.name for path in tmp_path.iterdir())

    first = _generate(broken, missing)
    second = _generate(broken, empty)

    assert (first, second) == (2, 2)
    assert not missing.exists()
    assert empty.is_dir() and not any(empty.iterdir())
    assert sorted(path.name for path in tmp_path.iterdir()) == before
    err = capsys.readouterr().err
    assert "Traceback" not in err
    assert "division by zero" in err


def test_a_copier_failure_is_code_2_without_a_stack_trace(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    needs_more = make_blueprint(tmp_path, extra_config="\nextra_answer:\n  type: str\n")

    code = _generate(needs_more, tmp_path / "out")

    err = capsys.readouterr().err
    assert code == 2
    assert err.splitlines()[-1].startswith("error: ")
    assert "Traceback" not in err
    assert not (tmp_path / "out").exists()


def test_the_spec_is_copied_byte_for_byte(blueprint: Blueprint, tmp_path: Path) -> None:
    assert _generate(blueprint, tmp_path / "out") == 0

    copied = (tmp_path / "out" / "celian.spec.yaml").read_bytes()
    assert copied == GOLDEN_SPEC.read_bytes()


def test_the_lock_records_the_blueprint_sha_and_the_resolved_options(
    blueprint: Blueprint, tmp_path: Path
) -> None:
    assert _generate(blueprint, tmp_path / "out") == 0

    lock = yaml.safe_load((tmp_path / "out" / "celian.lock.yaml").read_text(encoding="utf-8"))
    assert lock["blueprint_sha"] == blueprint.sha
    assert lock["schema_version"] == 1
    bricks = {(one["brick"], one["target"]): one for one in lock["bricks"]}
    database = bricks[("database", "gcp")]
    assert database["mode"] == "managed"
    assert database["service"]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", database["verified_on"])
    assert ("database", "local") in bricks and ("cache", "gcp") in bricks


def test_the_lock_lists_every_resolved_brick_of_the_resolution(
    blueprint: Blueprint, tmp_path: Path
) -> None:
    assert _generate(blueprint, tmp_path / "out") == 0

    spec = load_spec(GOLDEN_SPEC, "golden").data
    resolution = resolve(spec, load_catalog(REAL_CATALOG), "golden")
    lock = yaml.safe_load((tmp_path / "out" / "celian.lock.yaml").read_text(encoding="utf-8"))
    assert [(one["brick"], one["target"]) for one in lock["bricks"]] == [
        (one.brick, one.target) for one in resolution.bricks
    ]


def test_a_git_repository_is_initialised_without_a_commit(
    blueprint: Blueprint, tmp_path: Path
) -> None:
    assert _generate(blueprint, tmp_path / "out") == 0

    out = tmp_path / "out"
    assert (out / ".git").is_dir()
    assert git(out, "rev-parse", "--is-inside-work-tree") == "true"
    assert git(out, "rev-list", "--all", "--count") == "0"
    assert git(out, "rev-parse", "--show-toplevel") == str(out.resolve())


def test_every_step_shows_its_duration(
    blueprint: Blueprint, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _generate(blueprint, tmp_path / "out") == 0

    lines = [line for line in capsys.readouterr().out.splitlines() if line.startswith("step ")]
    names = [STEP_LINE.match(line).group("name") for line in lines if STEP_LINE.match(line)]
    assert len(names) == len(lines)
    assert names == [
        "guards", "validate", "render", "copy-spec", "write-lock", "git-init", "base-tree"
    ]


def test_the_command_line_generates(
    blueprint: Blueprint, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli, "DEFAULT_BLUEPRINT", blueprint.path)
    monkeypatch.setattr(cli, "DEFAULT_CATALOG", REAL_CATALOG)
    out = tmp_path / "out"

    code = cli.main(["generate", str(GOLDEN_SPEC), str(out), "--blueprint-ref", blueprint.sha])

    assert code == 0
    assert (out / "celian.lock.yaml").is_file()
    assert capsys.readouterr().out.rstrip().splitlines()[-1].startswith("ok: ")


def test_the_default_blueprint_ref_is_the_head_of_the_celian_repository(
    blueprint: Blueprint, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cli, "DEFAULT_BLUEPRINT", blueprint.path)
    monkeypatch.setattr(cli, "DEFAULT_CATALOG", REAL_CATALOG)
    out = tmp_path / "out"

    assert cli.main(["generate", str(GOLDEN_SPEC), str(out)]) == 0

    lock = yaml.safe_load((out / "celian.lock.yaml").read_text(encoding="utf-8"))
    assert lock["blueprint_sha"] == blueprint.sha


def test_a_blueprint_that_is_not_a_git_repository_is_a_code_2(
    blueprint: Blueprint, tmp_path: Path
) -> None:
    shutil.rmtree(blueprint.path / ".git")

    assert _generate(blueprint, tmp_path / "out") == 2
    assert not (tmp_path / "out").exists()


# Data given to Copier (T059, T060).


def test_the_platform_values_come_from_the_catalog(
    tmp_path: Path,
) -> None:
    blueprint = make_blueprint(
        tmp_path,
        extra_files={f"{MINI}/platform.txt.jinja": "{{ postgres_major }} {{ cache_engine_line }}\n"},
    )

    assert _generate(blueprint, tmp_path / "out") == 0

    assert (tmp_path / "out" / "platform.txt").read_text(encoding="utf-8") == "18 9.1\n"


def test_the_project_values_reach_the_templates(tmp_path: Path) -> None:
    template = (
        "{{ project_description }}|{{ profile }}|{{ gcp_project_id }}|{{ gcp_region }}"
        "|{{ owners | join(',') }}\n"
    )
    blueprint = make_blueprint(tmp_path, extra_files={f"{MINI}/project.txt.jinja": template})

    assert _generate(blueprint, tmp_path / "out") == 0

    text = (tmp_path / "out" / "project.txt").read_text(encoding="utf-8")
    assert text == (
        "Projet de référence du blueprint SaaS B2B de CELIAN.|standard|celian-golden-example"
        "|europe-west9|@Endikk\n"
    )


def test_open_fields_reach_copier_sorted_with_brick_target_field_and_owner(
    tmp_path: Path,
) -> None:
    blueprint = make_blueprint(tmp_path, extra_files=WIRING)
    spec = load_spec(GOLDEN_SPEC, "golden").data
    expected = [
        f"{one.brick} {one.target} {one.field} {neutral_owner(one.owner)}"
        for one in resolve(spec, load_catalog(REAL_CATALOG), "golden").open_fields
    ]
    assert any(line.startswith("cache gcp auth-policy ") for line in expected)

    assert _generate(blueprint, tmp_path / "out") == 0

    text = (tmp_path / "out" / "open_fields.txt").read_text(encoding="utf-8")
    assert [line for line in text.splitlines() if line] == expected


def test_a_template_that_ignores_the_open_fields_still_renders(
    blueprint: Blueprint, tmp_path: Path
) -> None:
    assert _generate(blueprint, tmp_path / "out") == 0

    assert not (tmp_path / "out" / "open_fields.txt").exists()


def test_the_extra_data_of_the_integrator_reaches_the_templates(tmp_path: Path) -> None:
    blueprint = make_blueprint(
        tmp_path, extra_files={f"{MINI}/c4.txt.jinja": "{{ c4_context }}\n"}
    )

    assert _generate(blueprint, tmp_path / "out", extra_data={"c4_context": "graph TD"}) == 0

    assert (tmp_path / "out" / "c4.txt").read_text(encoding="utf-8") == "graph TD\n"
