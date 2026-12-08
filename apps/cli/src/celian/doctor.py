"""`celian doctor`: the tools of the full path, looked up before the interview (spec 004, T005; FR-002; RS-03).

The list is apps/plugin/data/prerequisites.yaml: one entry per tool, with the steps
that need it and its official install link, read on a date. Each name is
looked up with shutil.which, which reads the file system and nothing else,
on the PATH that `check` uses: absolute folders that exist
(toolrun.clean_path, RS-07 point 2f; S37-6). An empty, `.` or relative entry
would find a tool that `check` then refuses. For the missing tools that
tests/tools/install.sh installs, doctor prints no link but one last line,
`install: <command>`, the script of the golden repo of this clone, which pins
each version and checks each SHA-256 (tool_install.py; trial T022, E43-1):
the official page sent the agent of the skill to a package manager, which
installed another version than the project wants. Without a printable folder
of the tools, there is no such line and each tool keeps its link (S43-4).
doctor starts no process, so it
reads no version: the CLI starts Git alone (tests/cli/test_no_cloud_no_secret.py),
and the closed list of the commands it may start is for the security review
(spec 004, T011).

Exit codes (specs/004-claude-code-plugin/contracts/cli-plugin.md): 0 every
tool is found; 2 a tool is missing, one line `missing: <tool>: <link>` each in
the order of the list, the link replaced by PINNED_NOTE for a tool of the
script, then the line `install:` when there is one; or the list cannot be read.
"""

from __future__ import annotations

import datetime
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from celian.exitcodes import EXIT_ENVIRONMENT, EXIT_OK
from celian.findings import ROOT_PATH, Finding, error, pointer
from celian.strict_yaml import load_document
from celian.tool_install import GOLDEN, PINNED_NOTE, install_command
from celian.toolrun import clean_path
from celian.validate import REPO_ROOT

DEFAULT_PREREQUISITES = REPO_ROOT / "apps" / "plugin" / "data" / "prerequisites.yaml"
STEPS = frozenset({"generate", "hooks", "check", "test", "up", "commit", "push"})
ENTRY_KEYS = frozenset({"name", "steps", "install", "read_on"})
# true when tests/tools/install.sh of the project installs the tool at the
# version it pins (E43-1); absent means false.
OPTIONAL_KEYS = frozenset({"pinned"})
# A plain executable name: shutil.which looks a name with a slash up as a path,
# outside the PATH.
TOOL_NAME = re.compile(r"[a-z0-9][a-z0-9._-]*")
# The link is printed on the terminal: printable ASCII, no space, so that a
# list given by --prerequisites writes no control sequence there.
INSTALL_LINK = re.compile(r"https://[\x21-\x7e]+")
SHAPE_MESSAGE = "expected one key, tools, a list of one entry or more"
ENTRY_MESSAGE = (
    f"expected the keys {', '.join(sorted(ENTRY_KEYS))}, optionally pinned, and no other"
)
PINNED_MESSAGE = "expected true or false: whether tests/tools/install.sh installs the tool"
NAME_MESSAGE = (
    "expected a plain executable name, looked up on the PATH: "
    "lower case letters, digits, dot, dash or underscore, no slash"
)
INSTALL_MESSAGE = (
    "expected an https:// link to the official install page, in printable ASCII without spaces"
)
READ_ON_MESSAGE = "expected the date the install link was read, as YYYY-MM-DD"
STEPS_MESSAGE = f"expected a list of one step or more among {', '.join(sorted(STEPS))}"


@dataclass(frozen=True)
class Tool:
    """A tool of the full path and the page that installs it."""

    name: str
    install: str
    pinned: bool = False


@dataclass(frozen=True)
class Diagnosis:
    """Exit code, the lines for the output stream and those for the error stream."""

    code: int
    out: tuple[str, ...]
    err: tuple[str, ...]


def diagnose(path: Path, shown: str) -> Diagnosis:
    tools, findings = load_prerequisites(path, shown)
    if findings:
        return Diagnosis(EXIT_ENVIRONMENT, (), tuple(finding.render() for finding in findings))
    # No project here: doctor runs before there is one (S37-6, S39-5).
    searched = clean_path(None)
    missing = tuple(tool for tool in tools if shutil.which(tool.name, path=searched) is None)
    if missing:
        return Diagnosis(EXIT_ENVIRONMENT, (), _missing_lines(missing))
    return Diagnosis(EXIT_OK, (f"ok: {shown}: {len(tools)} tools found on the PATH",), ())


def _missing_lines(missing: tuple[Tool, ...]) -> tuple[str, ...]:
    """One line per missing tool, then the install line of the tools the script installs."""
    command = install_command(GOLDEN, [tool.name for tool in missing if tool.pinned])
    pinned = {tool.name for tool in missing if tool.pinned} if command is not None else set()
    lines = [
        f"missing: {tool.name}: {PINNED_NOTE if tool.name in pinned else tool.install}"
        for tool in missing
    ]
    if command is not None:
        lines.append(f"install: {command}")
    return tuple(lines)


def load_prerequisites(path: Path, shown: str) -> tuple[tuple[Tool, ...], tuple[Finding, ...]]:
    """The tools of the list, or the findings that keep it from being read."""
    loaded = load_document(path, shown)
    if loaded.findings:
        return (), loaded.findings
    entries = _entries(loaded.data)
    if entries is None:
        return (), (error(shown, ROOT_PATH, "prerequisites-shape", SHAPE_MESSAGE),)
    entry_findings = [
        found for index, entry in enumerate(entries) for found in _entry_findings(entry, index, shown)
    ]
    findings = (*entry_findings, *_duplicate_findings(entries, shown))
    if findings:
        return (), findings
    tools = (Tool(entry["name"], entry["install"], entry.get("pinned", False)) for entry in entries)
    return tuple(tools), ()


def _entries(data: Any) -> list[Any] | None:
    if not isinstance(data, dict) or set(data) != {"tools"}:
        return None
    entries = data["tools"]
    return entries if isinstance(entries, list) and entries else None


def _entry_findings(entry: Any, index: int, shown: str) -> list[Finding]:
    if not isinstance(entry, dict) or not ENTRY_KEYS <= set(entry) <= ENTRY_KEYS | OPTIONAL_KEYS:
        return [error(shown, pointer(("tools", index)), "tool-entry", ENTRY_MESSAGE)]
    if not isinstance(entry.get("pinned", False), bool):
        return [error(shown, pointer(("tools", index, "pinned")), "pinned", PINNED_MESSAGE)]
    checks = (
        ("name", "tool-name", _is_plain_name(entry["name"]), NAME_MESSAGE),
        ("install", "install-link", _is_https(entry["install"]), INSTALL_MESSAGE),
        ("read_on", "read-on", _is_date(entry["read_on"]), READ_ON_MESSAGE),
        ("steps", "steps", _are_steps(entry["steps"]), STEPS_MESSAGE),
    )
    return [
        error(shown, pointer(("tools", index, key)), rule, message)
        for key, rule, valid, message in checks
        if not valid
    ]


def _duplicate_findings(entries: list[Any], shown: str) -> list[Finding]:
    names = [entry.get("name") if isinstance(entry, dict) else None for entry in entries]
    twice = [
        (index, name)
        for index, name in enumerate(names)
        if isinstance(name, str) and name in names[:index]
    ]
    return [
        error(shown, pointer(("tools", index, "name")), "duplicate-tool", f"{name} is listed twice")
        for index, name in twice
    ]


def _is_plain_name(value: Any) -> bool:
    return isinstance(value, str) and TOOL_NAME.fullmatch(value) is not None


def _is_https(value: Any) -> bool:
    return isinstance(value, str) and INSTALL_LINK.fullmatch(value) is not None


def _is_date(value: Any) -> bool:
    return isinstance(value, datetime.date) and not isinstance(value, datetime.datetime)


def _are_steps(value: Any) -> bool:
    return (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(step, str) and step in STEPS for step in value)
    )
