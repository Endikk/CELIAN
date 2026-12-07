"""Every text file of a render ends as the hook end-of-file-fixer wants it (spec 004, T019).

`celian check` runs the hooks of the project on all its files right after
`generate` (contracts/cli-plugin.md), and a hook that modifies a file of the
blueprint makes the check fail with `blueprint`. The golden repo passes the
hooks of CELIAN, but the other combinations are rendered from the same
templates with other branches of their conditions, and a branch left out can
leave a blank line at the end. The plugin trial of step 36 found two on
`gcp-only` (E36-2): `Taskfile.yml` and `policy/platform_values_test.rego`.

The rule is the one of end-of-file-fixer in pre-commit-hooks v6.0.0, the rev
of the `.pre-commit-config.yaml` of the render: « ensures that a file is
either empty, or ends with one newline » (`.pre-commit-hooks.yaml` of that
rev, `types: [text]`), a newline being `\\n`, `\\r\\n` or `\\r`
(`pre_commit_hooks/end_of_file_fixer.py`), both read on 2026-12-07 in the
pre-commit cache of the workstation, at the commit
3e8a8703264a2f4a69428a0aa4dcb512790b2c8c. A file that holds a NUL byte counts
as binary and is skipped; the `exclude` of the hook comes from the
`.pre-commit-config.yaml` of the render itself.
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

from render import EXAMPLES, rendered  # noqa: E402


def _blueprint_fixture():
    """The `isolated_environment` fixture of tests/blueprint/conftest.py, reused as it is."""
    path = BLUEPRINT_TESTS / "conftest.py"
    loaded = importlib.util.spec_from_file_location("blueprint_conftest_end_of_file", path)
    assert loaded is not None and loaded.loader is not None
    module = importlib.util.module_from_spec(loaded)
    loaded.loader.exec_module(module)
    return module.isolated_environment


isolated_environment = _blueprint_fixture()
pytestmark = pytest.mark.usefixtures("isolated_environment")

SPECS = ["local-lite.yaml", "local-standard.yaml", "both-lite.yaml", "golden.yaml", "gcp-only.yaml"]
HOOK = "end-of-file-fixer"
NEWLINES = (b"\n", b"\r\n", b"\r")


def _exclude(project: Path) -> re.Pattern[str] | None:
    """The `exclude` of end-of-file-fixer in the `.pre-commit-config.yaml` of the render."""
    config = yaml.safe_load((project / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
    hooks = [hook for repo in config["repos"] for hook in repo["hooks"] if hook["id"] == HOOK]
    assert len(hooks) == 1, f"the render declares {HOOK} {len(hooks)} time(s)"
    pattern = hooks[0].get("exclude")
    return re.compile(pattern) if pattern else None


def _ends_as_the_hook_wants(content: bytes) -> bool:
    if content == b"":
        return True
    body = content.rstrip(b"\r\n")
    return body != b"" and content[len(body) :] in NEWLINES


@pytest.mark.parametrize("spec", SPECS)
def test_every_text_file_is_empty_or_ends_with_one_newline(spec: str) -> None:
    project = rendered(EXAMPLES / spec)
    exclude = _exclude(project)

    wrong = []
    for path in sorted(project.rglob("*")):
        name = path.relative_to(project).as_posix()
        if name == ".git" or name.startswith(".git/") or not path.is_file() or path.is_symlink():
            continue
        if exclude is not None and exclude.search(name):
            continue
        content = path.read_bytes()
        if b"\x00" not in content and not _ends_as_the_hook_wants(content):
            wrong.append(f"{name}: ends with {content[-12:]!r}")

    assert wrong == [], f"{HOOK} would change these files of the render of {spec}: {wrong}"
