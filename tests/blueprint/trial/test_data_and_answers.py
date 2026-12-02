"""Data, answers file and project-owned files trial (spec 002, T010; FR-010, FR-011, FR-013).

RS-03, RS-04, RS-05; H12, H13; ADR-002, conditions 3, 5 and 7. Every trial
renders through `run_copy` the way the CLI will.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from pathlib import Path

import pytest
import yaml
from copier import run_copy
from copier.errors import UnsafeTemplateError

from trial_support import BASE_DATA, TemplateRepo, add_commit, git, init_repo

ANSWERS = ".copier-answers.yml"
FILES_IN_THE_BIG_TEMPLATE = 700


def answers_of(dst: Path) -> dict[str, object]:
    return yaml.safe_load((dst / ANSWERS).read_text(encoding="utf-8"))


def test_yaml_question_receives_a_nested_dict_and_a_list_from_data(
    template: TemplateRepo, render: Callable[..., Path], tmp_path: Path
) -> None:
    dst = render(template, tmp_path / "out")

    answers = answers_of(dst)
    assert answers["resolved"] == BASE_DATA["resolved"]
    assert answers["owners"] == ["@alice", "@bob"]
    assert (dst / "resolved.txt").read_text(encoding="utf-8") == (
        "postgres cloud-sql @alice,@bob\n"
    )


def test_key_that_is_not_a_question_stays_out_of_the_answers_but_reaches_templates(
    template: TemplateRepo, render: Callable[..., Path], tmp_path: Path
) -> None:
    extra = {**BASE_DATA, "undeclared_key": "visible"}

    with_key = render(template, tmp_path / "with", data=extra)
    without_key = render(template, tmp_path / "without")

    assert "undeclared_key" not in answers_of(with_key)
    assert (with_key / "probe.txt").read_text(encoding="utf-8") == "visible\n"
    assert (without_key / "probe.txt").read_text(encoding="utf-8") == "absent\n"


def test_missing_answer_fails_without_asking_and_writes_nothing(
    template: TemplateRepo, render: Callable[..., Path], tmp_path: Path
) -> None:
    incomplete = {key: value for key, value in BASE_DATA.items() if key != "project_name"}
    dst = tmp_path / "out"

    with pytest.raises(ValueError, match="project_name"):
        render(template, dst, data=incomplete)

    assert not dst.exists() or not any(dst.iterdir())


def test_answers_file_is_written_by_the_template_named_after_the_setting(
    template: TemplateRepo, render: Callable[..., Path], tmp_path: Path
) -> None:
    dst = render(template, tmp_path / "out")

    answers = answers_of(dst)
    assert {"_commit", "_src_path", "project_name", "targets", "owners", "resolved"} <= set(
        answers
    )
    assert answers["_src_path"] == str(template.path)


def test_commit_without_a_tag_is_the_abbreviated_sha(
    template: TemplateRepo, render: Callable[..., Path], tmp_path: Path
) -> None:
    dst = render(template, tmp_path / "out")

    commit = str(answers_of(dst)["_commit"])
    assert commit == git(template.path, "describe", "--tags", "--always")
    assert template.sha.startswith(commit)
    assert len(commit) < len(template.sha)


def test_commit_with_a_tag_is_the_tag_then_the_distance_from_it(
    template: TemplateRepo, render: Callable[..., Path], tmp_path: Path
) -> None:
    git(template.path, "tag", "v1.0.0")
    tagged = render(template, tmp_path / "tagged")
    newer_sha = add_commit(template.path)
    newer = render(template, tmp_path / "newer", sha=newer_sha)

    assert answers_of(tagged)["_commit"] == "v1.0.0"
    after_tag = str(answers_of(newer)["_commit"])
    found = re.fullmatch(r"v1\.0\.0-1-g([0-9a-f]+)", after_tag)
    assert found, after_tag
    assert newer_sha.startswith(found.group(1))


def test_skip_if_exists_keeps_project_edits_and_recreates_a_missing_file(
    template: TemplateRepo, render: Callable[..., Path], tmp_path: Path
) -> None:
    dst = render(template, tmp_path / "out")
    original = (dst / "src" / "app.txt").read_text(encoding="utf-8")
    (dst / "src" / "app.txt").write_text("edited by the project\n", encoding="utf-8")
    (dst / "README.md").write_text("edited by the project\n", encoding="utf-8")

    render(template, dst, overwrite=True)

    assert (dst / "src" / "app.txt").read_text(encoding="utf-8") == "edited by the project\n"
    assert (dst / "README.md").read_text(encoding="utf-8") == "# demo\n\nOwners: @alice, @bob\n"
    (dst / "src" / "app.txt").unlink()
    render(template, dst, overwrite=True)
    assert (dst / "src" / "app.txt").read_text(encoding="utf-8") == original


def test_a_template_with_tasks_is_refused_without_trust_and_runs_nothing(
    make_template: Callable[..., TemplateRepo],
    render: Callable[..., Path],
    tmp_path: Path,
) -> None:
    risky = make_template("_tasks:\n  - touch executed\n")
    dst = tmp_path / "out"

    with pytest.raises(UnsafeTemplateError):
        render(risky, dst)

    assert not (dst / "executed").exists()


def test_a_trust_entry_in_the_settings_file_would_let_the_same_template_run(
    make_template: Callable[..., TemplateRepo],
    render: Callable[..., Path],
    tmp_path: Path,
    isolated_environment: Path,
) -> None:
    """Why ADR-002 condition 7 points COPIER_SETTINGS_PATH at a file without `trust`."""
    risky = make_template("_tasks:\n  - touch executed\n")
    isolated_environment.write_text(
        f"trust:\n  - {risky.path}\n", encoding="utf-8"
    )

    dst = render(risky, tmp_path / "out")

    assert (dst / "executed").exists()


def test_rendering_700_files_takes_a_measured_time(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "big"
    sub = root / "blueprints" / "big"
    (sub / "k8s").mkdir(parents=True)
    (sub / "src").mkdir(parents=True)
    (root / "copier.yml").write_text(
        "_subdirectory: blueprints/big\nproject_name:\n  type: str\n", encoding="utf-8"
    )
    for number in range(500):
        (sub / "k8s" / f"plain-{number}.yaml").write_text(f"id: {number}\n", encoding="utf-8")
    for number in range(200):
        (sub / "src" / f"file-{number}.txt.jinja").write_text(
            f"{{{{ project_name }}}} {number}\n", encoding="utf-8"
        )
    sha = init_repo(root)

    dst = tmp_path / "out"
    started = time.perf_counter()
    run_copy(
        str(root), dst, data={"project_name": "demo"}, vcs_ref=sha, defaults=True, quiet=True
    )
    elapsed = time.perf_counter() - started

    rendered = [path for path in dst.rglob("*") if path.is_file()]
    assert len(rendered) == FILES_IN_THE_BIG_TEMPLATE
    with capsys.disabled():
        print(f"\nRENDER_700_FILES_SECONDS={elapsed:.2f}")
    assert elapsed < 120
