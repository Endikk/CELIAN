"""The examples of schema/examples/ against the schema (T017; FR-003; SC-001, SC-002; US-003).

Each invalid file states in its header the errors it must raise, and only
those, one per line: `# expect: <JSON pointer> <keyword>`. The root is "/".
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from spec_testing import INVALID_DIR, VALID_DIR, Finding, findings_of, load_yaml

EXPECT = re.compile(r"^#\s+expect: (\S+) (\S+)\s*$")
STAGE_RESOLUTION = re.compile(r"^#\s+stage: resolution\s*$", re.MULTILINE)

REQUIRED_VALID = {
    "golden.yaml",
    "local-lite.yaml",
    "local-standard.yaml",
    "both-lite.yaml",
    "gcp-only.yaml",
    "second-project.yaml",
    "gcp-medium.yaml",
    "gcp-large.yaml",
}
# Cases of contracts/spec-v1.md that the schema alone refuses. The strict YAML
# cases (alias, duplicate key) and the trailing newline of a reason belong to
# the CLI loader and its rules (step 4, E3-1).
REQUIRED_INVALID = {
    "target-outside-matrix.yaml",
    "schema-version-missing.yaml",
    "schema-version-unknown.yaml",
    "unknown-key.yaml",
    "name-pattern.yaml",
    "name-too-long.yaml",
    "name-with-dots.yaml",
    "gcp-without-project-id.yaml",
    "gcp-without-region.yaml",
    "local-without-profile.yaml",
    "profile-without-local.yaml",
    "hosting-without-gcp.yaml",
    "gcp-without-hosting.yaml",
    "mode-unknown.yaml",
    "reason-empty.yaml",
    "reason-two-lines.yaml",
    "service-as-brick-value.yaml",
    "hosting-missing-brick.yaml",
    "hosting-extra-brick.yaml",
    "owner-email.yaml",
    "project-id-restricted.yaml",
    "region-pattern.yaml",
    "three-errors.yaml",
    "gcp-without-repository.yaml",
    "gcp-name-too-short.yaml",
    "gcp-name-too-long.yaml",
    "load-unknown.yaml",
    "load-without-gcp.yaml",
}


def expected_findings(path: Path) -> list[Finding]:
    found: list[Finding] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = EXPECT.match(line)
        if match is not None:
            found.append((match.group(1), match.group(2)))
    return sorted(found)


def is_refused_at_resolution(path: Path) -> bool:
    """A header line `# stage: resolution` says the schema accepts the file and the catalog refuses it."""
    return STAGE_RESOLUTION.search(path.read_text(encoding="utf-8")) is not None


def _files(directory: Path) -> list[Path]:
    return sorted(directory.glob("*.yaml"))


def test_the_required_valid_examples_exist() -> None:
    assert REQUIRED_VALID <= {path.name for path in _files(VALID_DIR)}


def test_the_required_invalid_examples_exist() -> None:
    assert REQUIRED_INVALID <= {path.name for path in _files(INVALID_DIR)}


@pytest.mark.parametrize("path", _files(VALID_DIR), ids=lambda path: path.name)
def test_a_valid_example_is_accepted(path: Path) -> None:
    assert findings_of(load_yaml(path)) == []


@pytest.mark.parametrize("path", _files(INVALID_DIR), ids=lambda path: path.name)
def test_an_invalid_example_is_refused_with_the_announced_errors(path: Path) -> None:
    expected = expected_findings(path)
    assert expected, f"{path.name}: no `# expect:` line in the header"
    if is_refused_at_resolution(path):
        # The schema accepts it: the catalog refuses it (T049, tests/cli/test_validate.py).
        assert findings_of(load_yaml(path)) == []
    else:
        assert findings_of(load_yaml(path)) == expected


def test_three_errors_come_out_in_one_pass() -> None:
    path = INVALID_DIR / "three-errors.yaml"
    assert len(expected_findings(path)) == 3
    assert len(findings_of(load_yaml(path))) == 3


def test_the_golden_example_is_the_spec_of_the_contract() -> None:
    spec = load_yaml(VALID_DIR / "golden.yaml")
    assert spec["project"]["name"] == "saas-b2b"
    assert spec["targets"] == ["local", "gcp"]
    assert spec["profile"] == "standard"
