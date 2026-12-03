"""The guide of a render names only the CI jobs that the render has (spec 003, T031, E22-14).

docs/blueprint.md of a render describes the CI of the project. A job it names
between backticks, among the jobs that depend on the targets and the profile,
must be a job of a workflow of the render: a project without the local target
has no scan-images job, and must not be told it has one (RS-08). The paragraphs
that start with "Dans CELIAN" describe the CI of CELIAN, not of the project,
and are left out, as is a job named "de CELIAN" in the text.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

import pytest
import yaml

BLUEPRINT_TESTS = Path(__file__).resolve().parents[1] / "blueprint"
if str(BLUEPRINT_TESTS) not in sys.path:
    sys.path.insert(0, str(BLUEPRINT_TESTS))

from render import EXAMPLES, rendered  # noqa: E402  (the helper of tests/blueprint)


def _blueprint_fixture():
    """The `isolated_environment` fixture of tests/blueprint/conftest.py, reused as it is."""
    path = BLUEPRINT_TESTS / "conftest.py"
    loaded = importlib.util.spec_from_file_location("blueprint_conftest_docs", path)
    assert loaded is not None and loaded.loader is not None
    module = importlib.util.module_from_spec(loaded)
    loaded.loader.exec_module(module)
    return module.isolated_environment


isolated_environment = _blueprint_fixture()
pytestmark = pytest.mark.usefixtures("isolated_environment")

COMBINATIONS = {
    "local-lite": "local-lite.yaml",
    "local-standard": "local-standard.yaml",
    "both-lite": "both-lite.yaml",
    "both-standard": "golden.yaml",
    "gcp-only": "gcp-only.yaml",
}

# The jobs that exist or not depending on the targets and the profile.
JOBS_BY_COMBINATION = ("scan-images", "e2e-lite", "e2e-standard", "offline-standard", "gcp-on-kind")
# A job named "de CELIAN" is the job of CELIAN, not of the project.
SPAN = re.compile(r"`([a-z0-9-]+)`(?! de CELIAN)")


def _jobs(root: Path) -> set[str]:
    jobs: set[str] = set()
    for workflow in sorted((root / ".github" / "workflows").glob("*.yml")):
        document = yaml.safe_load(workflow.read_text(encoding="utf-8")) or {}
        for key, job in (document.get("jobs") or {}).items():
            jobs.add(key)
            if isinstance(job, dict) and isinstance(job.get("name"), str):
                jobs.add(job["name"])
    return jobs


def _paragraphs(markdown: str) -> list[str]:
    return [block for block in re.split(r"\n\s*\n", markdown) if block.strip()]


@pytest.mark.parametrize("combination", sorted(COMBINATIONS))
def test_the_guide_names_only_jobs_of_the_render(combination: str) -> None:
    root = rendered(EXAMPLES / COMBINATIONS[combination])
    jobs = _jobs(root)
    guide = (root / "docs" / "blueprint.md").read_text(encoding="utf-8")
    named = {
        name
        for paragraph in _paragraphs(guide)
        if not paragraph.lstrip().startswith("Dans CELIAN")
        for name in SPAN.findall(paragraph)
        if name in JOBS_BY_COMBINATION
    }
    assert sorted(named - jobs) == []
