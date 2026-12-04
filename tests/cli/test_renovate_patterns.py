"""The file patterns of renovate.json match files of the repository (spec 002, E14-3, E14-4; SECU review of 2026-12-03).

The Renovate of CELIAN reads the blueprint, whose folders and some files have
names made of a Jinja condition. A pattern that matches nothing is silent: the
digests of Postgres, Valkey, kind, Envoy and Flux, or the pins of an action,
would stop receiving fixes without any alert. Renovate has not been run on the
repository, so these tests apply each pattern of renovate.json to the paths
that `git ls-files` lists, and each matchStrings expression to the files that
its patterns select.

A pattern is `/.../`, a JavaScript regular expression. The ones of this file
use nothing that Python reads differently, except the named group `(?<name>`,
written `(?P<name>` in Python.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]
CONFIG: dict[str, Any] = json.loads((REPO / "renovate.json").read_text(encoding="utf-8"))
BLUEPRINT = "blueprints/saas-b2b/"
# A default pattern of the github-actions manager, repeated because a list in
# renovate.json replaces the default one (documentation of the manager, read on
# 2026-12-03). No composite action lives in the repository yet: the pattern is
# kept so that one added later is read.
KEPT_WITHOUT_FILE = {r"/(^|/)action\.ya?ml$/"}
# e2e.yml has one file per profile (spec 003, D23): both carry pinned actions.
# scan-images.yml is the scan of a project without the local target (T039).
CONDITIONAL_FILES = [
    "{% if 'gcp' in targets %}gcp-plan.yml{% endif %}",
    "{% if 'local' not in targets %}scan-images.yml{% endif %}",
    "{% if 'local' in targets and profile == 'lite' %}e2e.yml{% endif %}",
    "{% if 'local' in targets and profile == 'standard' %}e2e.yml{% endif %}",
    "{% if 'local' in targets and 'gcp' in targets %}gcp-on-kind.yml{% endif %}",
]
PRECOMMIT_TEMPLATE = f"{BLUEPRINT}.pre-commit-config.yaml.jinja"
# The test data of the policies of the gcp layer holds providers made up to be
# refused, such as evil/google: Renovate failed to look it up (dashboard #137,
# spec 003, T041), so these files are hidden from every manager.
POLICY_TESTDATA = "/policy/testdata/"
FAKE_PROVIDER = f"{BLUEPRINT}{{% if 'gcp' in targets %}}gcp{{% endif %}}/policy/testdata/untrusted-provider-source.tf"
# The top ignorePaths of CELIAN before T041: the list of the preset
# :ignoreModulesAndTests, which a top list replaces, and golden/** (D15).
PRESET_AND_GOLDEN = [
    "**/node_modules/**",
    "**/bower_components/**",
    "**/vendor/**",
    "**/examples/**",
    "**/__tests__/**",
    "**/test/**",
    "**/tests/**",
    "**/__fixtures__/**",
    "golden/**",
]


def _tracked() -> list[str]:
    done = subprocess.run(["git", "ls-files", "-z"], cwd=REPO, check=True, capture_output=True, text=True)
    return [name for name in done.stdout.split("\0") if name]


def _python(expression: str) -> re.Pattern[str]:
    """A JavaScript expression as Python reads it: only the named groups differ."""
    return re.compile(re.sub(r"\(\?<(?![=!])", "(?P<", expression))


def _body(pattern: str) -> str:
    assert pattern.startswith("/") and pattern.endswith("/"), pattern
    return pattern[1:-1]


def _patterns() -> list[tuple[str, str]]:
    """(manager, pattern) for every managerFilePatterns of renovate.json."""
    found = [(key, item) for key, value in CONFIG.items() if isinstance(value, dict) for item in value.get("managerFilePatterns", [])]
    for index, manager in enumerate(CONFIG.get("customManagers", [])):
        found.extend((f"customManagers[{index}]", item) for item in manager["managerFilePatterns"])
    return found


def _selected(patterns: list[str], files: list[str]) -> list[str]:
    return [name for name in files if any(_python(_body(item)).search(name) for item in patterns)]


def _glob(pattern: str) -> re.Pattern[str]:
    """A glob of ignorePaths as minimatch reads it with dot: true: `**` spans folders, `*` and `?` stay in one."""
    parts = pattern.split("/")
    out = []
    for index, part in enumerate(parts):
        last = index == len(parts) - 1
        if part == "**":
            out.append(".*" if last else "(?:[^/]+/)*")
            continue
        body = "".join("[^/]*" if char == "*" else "[^/]" if char == "?" else re.escape(char) for char in part)
        out.append(body if last else f"{body}/")
    return re.compile("".join(out))


def _hidden(ignore_paths: list[str], files: list[str]) -> list[str]:
    """The files that ignorePaths hide: a path that holds the entry, or that the glob matches.

    Same test as filterIgnoredFiles of lib/workers/repository/extract/file-match.ts,
    Renovate tag 45.12.0, read on 2026-12-04.
    """
    return [name for name in files if any(item in name or _glob(item).fullmatch(name) for item in ignore_paths)]


def _ignore_paths_of(manager: str) -> list[str]:
    """The regex object holds the ignorePaths of the custom managers; the others read the top list."""
    if manager.startswith("customManagers["):
        return CONFIG["regex"]["ignorePaths"]
    return CONFIG["ignorePaths"]


def test_there_are_patterns_to_check() -> None:
    assert len(_patterns()) >= 12


@pytest.mark.parametrize(("manager", "pattern"), _patterns(), ids=lambda value: str(value)[:60])
def test_every_pattern_matches_at_least_one_tracked_file(manager: str, pattern: str) -> None:
    if pattern in KEPT_WITHOUT_FILE:
        pytest.skip("kept default pattern, no file yet")
    files = _tracked()
    assert any(_python(_body(pattern)).search(name) for name in files), f"{manager}: {pattern} matches no file of git ls-files"


@pytest.mark.parametrize(("manager", "pattern"), _patterns(), ids=lambda value: str(value)[:60])
def test_every_pattern_matches_a_file_that_the_ignore_paths_leave(manager: str, pattern: str) -> None:
    """E14-10: Renovate drops the ignored files before it applies the patterns of a manager."""
    if pattern in KEPT_WITHOUT_FILE:
        pytest.skip("kept default pattern, no file yet")
    files = _tracked()
    hidden = set(_hidden(_ignore_paths_of(manager), files))
    left = [name for name in files if name not in hidden]
    assert any(_python(_body(pattern)).search(name) for name in left), f"{manager}: {pattern} matches only ignored files"


def test_the_glob_reads_the_entries_as_minimatch_does() -> None:
    assert _glob("**/tests/**").fullmatch("tests/tools/install.sh")
    assert _glob("**/tests/**").fullmatch("a/b/tests/c/d.sh")
    assert not _glob("**/tests/**").fullmatch("a/btests/c.sh")
    assert _glob("golden/**").fullmatch("golden/saas-b2b/x.yml")
    assert not _glob("golden/**").fullmatch("blueprints/golden/x.yml")


def test_the_test_data_of_the_policies_is_hidden_from_every_manager() -> None:
    """Dashboard #137: `Failed to look up terraform-provider package evil/google` (T041)."""
    files = _tracked()
    testdata = [name for name in files if POLICY_TESTDATA in name and not name.startswith("golden/")]
    assert FAKE_PROVIDER in testdata
    shown = sorted(set(testdata) - set(_hidden(CONFIG["ignorePaths"], testdata)))
    assert shown == [], f"the top ignorePaths leave {len(shown)} file(s) of policy test data to the managers, {shown[:3]}"
    # The regex object replaces the top list for the custom managers: none of
    # their patterns may select these files.
    for index, custom in enumerate(CONFIG["customManagers"]):
        read = _selected(custom["managerFilePatterns"], testdata)
        assert read == [], f"customManagers[{index}] reads policy test data: {read[:3]}"


def test_the_top_ignore_paths_hide_nothing_but_the_preset_golden_and_the_policy_test_data() -> None:
    files = _tracked()
    before = set(_hidden(PRESET_AND_GOLDEN, files))
    more = [name for name in _hidden(CONFIG["ignorePaths"], files) if name not in before and POLICY_TESTDATA not in name]
    assert more == [], f"the top ignorePaths hide {len(more)} more file(s): {more[:3]}"


def test_the_blueprint_files_that_a_default_manager_cannot_read_have_a_manager() -> None:
    """E14-3 (2): a name ending in `{% endif %}` and a `.jinja` file escape the default patterns."""
    files = _tracked()
    wanted = [f"{BLUEPRINT}.github/workflows/{name}" for name in CONDITIONAL_FILES] + [PRECOMMIT_TEMPLATE]
    for name in wanted:
        assert name in files, f"{name} is not tracked"
    every = [item for _manager, item in _patterns()]
    uncovered = [name for name in wanted if not _selected(every, [name])]
    assert uncovered == [], f"no pattern of renovate.json reads {uncovered}"


def test_the_conditional_workflows_are_read_by_the_github_actions_manager() -> None:
    patterns = CONFIG["github-actions"]["managerFilePatterns"]
    for name in CONDITIONAL_FILES:
        assert _selected(patterns, [f"{BLUEPRINT}.github/workflows/{name}"]), name
    assert _selected(patterns, [".github/workflows/ci.yml", f"{BLUEPRINT}.github/workflows/ci.yml"]) == [
        ".github/workflows/ci.yml",
        f"{BLUEPRINT}.github/workflows/ci.yml",
    ], "replacing the list must keep the default pattern"


def _precommit_manager() -> dict[str, Any]:
    managers = [one for one in CONFIG["customManagers"] if _selected(one["managerFilePatterns"], [PRECOMMIT_TEMPLATE])]
    assert len(managers) == 1, "exactly one custom manager reads the pre-commit template"
    return managers[0]


def test_the_precommit_manager_finds_every_pinned_hook_of_the_template() -> None:
    """Each `rev:` that pins a hook of GitHub, SHA and `# frozen:` tag, is read once."""
    text = (REPO / PRECOMMIT_TEMPLATE).read_text(encoding="utf-8")
    manager = _precommit_manager()
    assert manager["datasourceTemplate"] == "github-tags"
    (expression,) = manager["matchStrings"]
    found = [one.groupdict() for one in _python(expression).finditer(text)]
    pinned = re.findall(r"^\s+rev: [0-9a-f]{40}\s+# frozen: \S+$", text, flags=re.MULTILINE)
    assert len(pinned) >= 6
    assert len(found) == len(pinned), f"{len(found)} hooks read for {len(pinned)} pinned revs"
    for one in found:
        assert re.fullmatch(r"[0-9a-f]{40}", one["currentDigest"])
        assert re.fullmatch(r"[\w.-]+/[\w.-]+", one["depName"]), one
        assert one["currentValue"], one
    assert {"pre-commit/pre-commit-hooks", "renovatebot/pre-commit-hooks"} <= {one["depName"] for one in found}


def test_the_hooks_of_the_local_repo_are_not_read_as_a_pin() -> None:
    (expression,) = _precommit_manager()["matchStrings"]
    sample = "  - repo: local\n    hooks:\n      - id: x\n  - repo: https://example.org/a/b\n    rev: v1\n"
    assert _python(expression).search(sample) is None
