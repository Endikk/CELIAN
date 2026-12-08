"""Helpers shared by the tests of the project ADR (spec 004, T009; RS-06).

`make_project` writes what `celian generate` leaves for the ADR: the copy of
the spec and the lock, which dates the catalog. It skips Copier, whose render
the ADR commands never read; test_adr_lock.py proves that `generate` writes the
same lock. Every command goes through `cli.main`, the entry point of the
command line.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
import yaml
from celian import cli
from celian_catalog_testing import REAL_CATALOG

REPO = Path(__file__).resolve().parents[2]
EXAMPLES = REPO / "schema" / "examples" / "valid"
SCHEMA = REPO / "schema" / "spec.schema.json"
QUESTIONS = REPO / "apps" / "plugin" / "data" / "questions.yaml"
SPEC_COPY = "celian.spec.yaml"
LOCK_FILE = "celian.lock.yaml"
ADR_DIR = Path("docs") / "adr"
BLUEPRINT_SHA = "0123456789abcdef0123456789abcdef01234567"

# The five combinations of combinations.py and the example spec of each.
SPEC_OF = {
    "local-lite": "local-lite.yaml",
    "local-standard": "local-standard.yaml",
    "both-lite": "both-lite.yaml",
    "both-standard": "golden.yaml",
    "gcp-only": "gcp-only.yaml",
}
TARGETS_ADR = "ADR-001-targets.md"
PROFILE_ADR = "ADR-002-local-profile.md"
HOSTING_ADR = {
    "database": "ADR-003-database-hosting.md",
    "cache": "ADR-004-cache-hosting.md",
    "gateway": "ADR-005-gateway-hosting.md",
    "secrets": "ADR-006-secrets-hosting.md",
}
# R3, section 3.1: the number is fixed by field, a gap is wanted.
EXPECTED = {
    "local-lite": (TARGETS_ADR, PROFILE_ADR),
    "local-standard": (TARGETS_ADR, PROFILE_ADR),
    "both-lite": (TARGETS_ADR, PROFILE_ADR, *HOSTING_ADR.values()),
    "both-standard": (TARGETS_ADR, PROFILE_ADR, *HOSTING_ADR.values()),
    "gcp-only": (TARGETS_ADR, *HOSTING_ADR.values()),
}
COUNT = {"local-lite": 2, "local-standard": 2, "both-lite": 6, "both-standard": 6, "gcp-only": 5}

# The lines that bound the text of the agent (contracts/cli-plugin.md).
AGENT_SECTIONS = ("context", "consequences")
END_MARKER = "<!-- celian:agent end -->"
# Same pattern as tests/blueprint/test_neutral_text.py: no name of the team of CELIAN.
ROLES = "DSI|PO|ARCHI|DATA|DEV|OPS|SECU|FINOPS|QA|BENCH|DOC"
INTERNAL = re.compile(rf"Lucas|\[({ROLES})\]|\b(DSI|SECU|FINOPS|OPS|ARCHI|DEV)\b")
FINDING = re.compile(r"^error: (?P<file>\S+): (?P<path>/\S*): \[(?P<rule>adr-[a-z]+)\] .+$")


@dataclass(frozen=True)
class Run:
    code: int
    out: str
    err: str


def begin_marker(section: str) -> str:
    return f"<!-- celian:agent {section} -->"


def spec_data(combination: str) -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load((EXAMPLES / SPEC_OF[combination]).read_text("utf-8"))
    return loaded


def make_project(folder: Path, combination: str, catalog: Path = REAL_CATALOG) -> Path:
    """The spec copy and the lock of a generated project, without the render of Copier."""
    from celian.catalog import catalog_stamp
    from celian.check import check_spec
    from celian.generate import lock_text

    spec = EXAMPLES / SPEC_OF[combination]
    checked = check_spec(spec, spec.name, SCHEMA, catalog)
    assert checked.code == 0, checked.lines
    folder.mkdir(parents=True)
    (folder / SPEC_COPY).write_bytes(spec.read_bytes())
    stamp = catalog_stamp(catalog, checked.catalog)
    text = lock_text(BLUEPRINT_SHA, checked.data, checked.resolution, stamp)
    (folder / LOCK_FILE).write_text(text, encoding="utf-8")
    return folder


def run(capsys: pytest.CaptureFixture[str], *args: str) -> Run:
    code = cli.main(list(args))
    captured = capsys.readouterr()
    return Run(code, captured.out, captured.err)


def adr_write(capsys: pytest.CaptureFixture[str], project: Path, *extra: str) -> Run:
    return run(capsys, "adr-write", str(project), *extra)


def adr_check(capsys: pytest.CaptureFixture[str], project: Path, *extra: str) -> Run:
    return run(capsys, "adr-check", str(project), *extra)


def adr_files(project: Path) -> dict[str, str]:
    folder = project / ADR_DIR
    if not folder.is_dir():
        return {}
    return {path.name: path.read_text(encoding="utf-8") for path in sorted(folder.glob("ADR-*.md"))}


def header(text: str) -> Any:
    """The YAML header of an ADR, between the first two `---` lines."""
    assert text.startswith("---\n"), text[:80]
    block, separator, _ = text[len("---\n") :].partition("\n---\n")
    assert separator, "the header has no closing --- line"
    return yaml.safe_load(block)


def agent_text(text: str, section: str) -> str:
    """What stands between the marked lines of one section."""
    _, found, after = text.partition(begin_marker(section) + "\n")
    assert found, f"no marked line for {section}"
    content, closed, _ = after.partition(END_MARKER)
    assert closed, f"the section {section} is not closed"
    return content


def write_agent_text(project: Path, texts: dict[str, str] | None = None) -> None:
    """Fill each marked section of each ADR, the way the agent of the plugin does."""
    chosen = texts or {
        "context": "Contexte écrit par l'agent pour ce projet.",
        "consequences": "- Une conséquence positive.\n- Une conséquence négative.",
    }
    for path in sorted((project / ADR_DIR).glob("ADR-*.md")):
        text = path.read_text(encoding="utf-8")
        for section in AGENT_SECTIONS:
            begin = begin_marker(section) + "\n"
            before, _, after = text.partition(begin)
            _, _, rest = after.partition(END_MARKER)
            text = f"{before}{begin}\n{chosen[section]}\n\n{END_MARKER}{rest}"
        path.write_text(text, encoding="utf-8")


def written(
    capsys: pytest.CaptureFixture[str], folder: Path, combination: str, agent: bool = True
) -> Path:
    """A project whose ADR are written, and filled by the agent unless `agent` is False."""
    project = make_project(folder, combination)
    result = adr_write(capsys, project)
    assert result.code == 0, result.err
    if agent:
        write_agent_text(project)
    return project


def tree(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and not path.is_symlink()
    }


def catalog_entry(brick: str) -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load((REAL_CATALOG / f"{brick}.yaml").read_text("utf-8"))
    return loaded


def options_of(brick: str, target: str) -> list[dict[str, Any]]:
    found = catalog_entry(brick)["targets"][target]
    return list(found) if isinstance(found, list) else [found]


def facts_of(option: dict[str, Any]) -> list[str]:
    """The short facts of an option that an ADR cites as they are in the catalog."""
    facts = [option["service"], option["verified_on"], option["status"]]
    facts.append(option.get("license") or option["provider"])
    facts.extend([option["governance"]["model"], option["governance"]["body"]])
    if option.get("version"):
        facts.append(option["version"])
    for source in option["sources"]:
        facts.extend([source["url"], source["read_on"]])
    return facts


def findings(err: str) -> list[re.Match[str]]:
    """Every `error:` line of the error stream, each in the format of findings.py."""
    lines = [line for line in err.splitlines() if line.startswith("error: ")]
    matched = [FINDING.match(line) for line in lines]
    assert all(matched), lines
    return [one for one in matched if one is not None]


def rules(err: str) -> set[str]:
    return {one["rule"] for one in findings(err)}
