"""The five combinations of targets and profile render and pass the path tests (spec 002, T096; FR-016; SC-005; US-006; principle I).

The combinations are those of the table of the spec, one example each in
schema/examples/valid/: `local` with `lite`, `local` with `standard`, both
targets with `lite`, both targets with `standard` (the golden spec), and `gcp`
alone. A render must:
- come out of `generate` without error;
- hold the folder of each target it names, and no other (the layers arrive with
  steps 9 and 10: until they are merged these checks are red, and stay so);
- hold the parity control only with two targets (US-006, scenario 3);
- pass `tests/run-static.sh` of the render, which runs S06 (no layer names a
  service of another, no file outside `local/` names a tool of the PC) and the
  controls around it, with no cluster and no cloud credential.

A spec outside the table is refused by the CLI before anything is written.

The file is named test_matrix_combinations.py, not test_combinations.py as
tasks.md says: tests/cli/test_combinations.py has that name, and pytest, which
runs both folders in one session in the `cli` job, refuses two test modules of
the same name without a package (E13-14).

The static run needs the tools of `task check`. Without them the run is
skipped, and the reason is printed. With CELIAN_MATRIX_TOOLS=1 (the CI job,
which installs them) a missing tool fails the test instead.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from celian import cli

BLUEPRINT_TESTS = Path(__file__).resolve().parents[1] / "blueprint"
if str(BLUEPRINT_TESTS) not in sys.path:
    sys.path.insert(0, str(BLUEPRINT_TESTS))

from render import EXAMPLES, rendered  # noqa: E402  (the helper of tests/blueprint)


def _blueprint_fixture():
    """The `isolated_environment` fixture of tests/blueprint/conftest.py, reused as it is."""
    path = BLUEPRINT_TESTS / "conftest.py"
    loaded = importlib.util.spec_from_file_location("blueprint_conftest", path)
    assert loaded is not None and loaded.loader is not None
    module = importlib.util.module_from_spec(loaded)
    loaded.loader.exec_module(module)
    return module.isolated_environment


isolated_environment = _blueprint_fixture()
pytestmark = pytest.mark.usefixtures("isolated_environment")

REPO = Path(__file__).resolve().parents[2]
INVALID = REPO / "schema" / "examples" / "invalid"
LAYERS = ("local", "gcp")
PARITY_CONTROL = "tests/static/s07-parity.sh"
STATIC_TIMEOUT_SECONDS = 900
SHOWN_LINES = 40
# The tools of `task check` that the controls of the render call (the list of
# the static job of golden-saas-b2b.yml, and kubectl for S06 and S09).
STATIC_TOOLS = ("conftest", "kubeconform", "kubectl", "kustomize", "tofu", "trivy", "betterleaks")
TOOLS_REQUIRED = "CELIAN_MATRIX_TOOLS"

COMBINATIONS = {
    "local-lite": ("local-lite.yaml", ("local",)),
    "local-standard": ("local-standard.yaml", ("local",)),
    "both-lite": ("both-lite.yaml", ("local", "gcp")),
    "both-standard": ("golden.yaml", ("local", "gcp")),
    "gcp-only": ("gcp-only.yaml", ("gcp",)),
}
# Two more renders for the static job alone (decision of 2026-12-09): the load
# of the spec sizes the gcp layer, which only the static controls cover. They
# are not combinations of targets and profile, and no other job renders them.
STATIC_ONLY = {
    "both-medium": ("gcp-medium.yaml", ("local", "gcp")),
    "gcp-large": ("gcp-large.yaml", ("gcp",)),
}
RENDERED = {**COMBINATIONS, **STATIC_ONLY}
ALL = sorted(RENDERED)


def _spec(name: str) -> Path:
    return EXAMPLES / RENDERED[name][0]


def _targets(name: str) -> tuple[str, ...]:
    return RENDERED[name][1]


def test_the_table_holds_the_five_examples_of_the_spec() -> None:
    assert len(COMBINATIONS) == 5
    assert sorted(STATIC_ONLY) == ["both-medium", "gcp-large"]
    assert not set(STATIC_ONLY) & set(COMBINATIONS)
    assert all(_spec(name).is_file() for name in ALL)


@pytest.mark.parametrize("name", ALL)
def test_the_combination_renders_without_error(name: str) -> None:
    project = rendered(_spec(name))

    assert (project / "tests" / "run-static.sh").is_file()
    assert (project / ".copier-answers.yml").is_file()


@pytest.mark.parametrize("name", ALL)
def test_the_render_holds_the_folder_of_each_target_and_no_other(name: str) -> None:
    project = rendered(_spec(name))
    named = _targets(name)

    folders = {layer: (project / layer).is_dir() for layer in LAYERS}

    assert folders == {layer: layer in named for layer in LAYERS}


@pytest.mark.parametrize("name", ALL)
def test_the_parity_control_exists_with_two_targets_only(name: str) -> None:
    project = rendered(_spec(name))

    assert (project / PARITY_CONTROL).is_file() is (len(_targets(name)) == 2)


def _missing_tools() -> list[str]:
    return [tool for tool in STATIC_TOOLS if shutil.which(tool) is None]


@pytest.mark.parametrize("name", ALL)
def test_the_path_tests_pass_on_the_render(name: str, tmp_path: Path) -> None:
    missing = _missing_tools()
    if missing and os.environ.get(TOOLS_REQUIRED) != "1":
        pytest.skip(f"tools of task check not on the PATH: {', '.join(missing)}")
    assert missing == [], f"{TOOLS_REQUIRED}=1 and tools missing from the PATH: {missing}"
    # A copy: the run may write into the folder, and the render is shared by the
    # tests of tests/blueprint that run in the same process.
    project = tmp_path / "project"
    shutil.copytree(rendered(_spec(name)), project, symlinks=True)

    done = subprocess.run(
        ["bash", "tests/run-static.sh"],
        cwd=project,
        capture_output=True,
        text=True,
        timeout=STATIC_TIMEOUT_SECONDS,
        check=False,
    )

    output = (done.stdout + done.stderr).splitlines()
    assert done.returncode == 0, "run-static.sh failed:\n" + "\n".join(output[-SHOWN_LINES:])
    parity_ran = any(line.startswith("ok    S07") for line in done.stdout.splitlines())
    assert parity_ran is (len(_targets(name)) == 2)


def _refused(spec: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> str:
    destination = tmp_path / "project"
    code = cli.main(["generate", str(spec), str(destination)])
    messages = capsys.readouterr().err

    assert code == cli.EXIT_REFUSED, messages
    assert not destination.exists()
    return messages


@pytest.mark.parametrize(
    "example",
    ["target-outside-matrix", "profile-without-local", "local-without-profile"],
)
def test_the_cli_refuses_an_example_outside_the_table(
    example: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    messages = _refused(INVALID / f"{example}.yaml", tmp_path, capsys)

    assert messages.strip() != ""


@pytest.mark.parametrize(
    ("source", "old", "new"),
    [
        ("both-lite.yaml", "profile: lite\n", ""),
        ("gcp-only.yaml", "targets: [gcp]\n", "targets: [gcp]\nprofile: lite\n"),
        ("local-lite.yaml", "profile: lite\n", "profile: full\n"),
    ],
    ids=["both-without-profile", "gcp-with-profile", "unknown-profile"],
)
def test_the_cli_refuses_a_valid_example_changed_to_leave_the_table(
    source: str, old: str, new: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = (EXAMPLES / source).read_text(encoding="utf-8")
    assert old in text
    changed = tmp_path / "changed.yaml"
    changed.write_text(text.replace(old, new, 1), encoding="utf-8")

    messages = _refused(changed, tmp_path, capsys)

    assert "profile" in messages
