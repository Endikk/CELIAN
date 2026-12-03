"""No script of a render calls a file that the render lacks, reads a variable never assigned, or stays without a caller in tests/scan/ (spec 003, T022 and T023; FR-012; D28, RS-08).

Four controls on each of the five combinations, rendered by the CLI:
- a call in the position of a command (`bash <path>`, `sh <path>`,
  `source <path>`, `. <path>`) leads to a file of the render. The calls are
  read in every shell script (a *.sh file, or a file whose first line is a
  shell shebang), in the Taskfiles (Taskfile.yml, local/tasks/, gcp/tasks/),
  in the hooks of .pre-commit-config.yaml and in the `run:` steps of the
  workflows, comments and here-documents left out. A position of a command is
  the start of a line, a list item or a value of YAML, or what follows `;`,
  `&&`, `||`, `|`, `(`, `$(`, a backtick, `--`, a keyword (`then`, `do`,
  `if`...) or an assignment of the environment. A path is checked when it is
  written out: relative to the root of the render (the scripts move there
  first; a workflow step to its working-directory), to the folder of the
  script (`$(dirname -- "${BASH_SOURCE[0]}")`), or through a variable of the
  same file assigned once to such a path. A path that depends on the run (a
  loop variable, $RUNNER_TEMP, an argument) is not checked, nor a path that
  leaves the render (code that runs only inside CELIAN);
- every script of tests/scan/ has a caller: a file outside tests/scan/, or a
  script of tests/scan/ that has one;
- the installer of the tools offers kind only when the render has the local
  target, which holds the version of kind (E14-11);
- shellcheck finds no SC2154, a variable referenced and never assigned, in the
  shell scripts of the render (T023). Each render runs its own shellcheck
  hook in its CI (.github/workflows/ci.yml of the project), which a variable
  assigned under one target and read under all would fail. This control uses
  the shellcheck of the PATH: 0.11.0 on the workstation, the version of the
  hook of the render (shellcheck-py v0.11.0.1), and 0.11.0-2 on ubuntu-latest
  (Ubuntu 26.04, image 20261122.9.1, apt packages of
  https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2604-Readme.md,
  read on 2026-12-03). Without shellcheck it is skipped, and the reason is
  printed; with CELIAN_MATRIX_TOOLS=1, which the static part of the matrix
  sets, a missing shellcheck fails it.

The messages name the combination, the file and the line (FR-015).
"""

from __future__ import annotations

import importlib.util
import os
import posixpath
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from functools import lru_cache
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
    loaded = importlib.util.spec_from_file_location("blueprint_conftest_calls", path)
    assert loaded is not None and loaded.loader is not None
    module = importlib.util.module_from_spec(loaded)
    loaded.loader.exec_module(module)
    return module.isolated_environment


isolated_environment = _blueprint_fixture()
pytestmark = pytest.mark.usefixtures("isolated_environment")

COMBINATIONS = {
    "local-lite": ("local-lite.yaml", ("local",)),
    "local-standard": ("local-standard.yaml", ("local",)),
    "both-lite": ("both-lite.yaml", ("local", "gcp")),
    "both-standard": ("golden.yaml", ("local", "gcp")),
    "gcp-only": ("gcp-only.yaml", ("gcp",)),
}
ALL = sorted(COMBINATIONS)
TOOLS_REQUIRED = "CELIAN_MATRIX_TOOLS"
SCAN_FOLDER = "tests/scan/"
INSTALLER = "tests/tools/install.sh"
SHELLCHECK_TIMEOUT_SECONDS = 300

HERE = "@HERE@"
SEPARATOR = r"(?:^|[;&|(`{]|\$\(|(?<=\s)--)"
KEYWORDS = r"(?:(?:then|do|else|elif|if|while|until|!|exec|time|command)\s+)*"
ENVIRONMENT = r"(?:[A-Za-z_][A-Za-z0-9_]*=\S*\s+)*"
CALL = re.compile(SEPARATOR + r"\s*" + KEYWORDS + ENVIRONMENT + r"(?<![\w./-])(?P<verb>bash|sh|source|\.)\s+(?P<rest>.*)$")
# The characters at which a separator of CALL starts ("--" starts with "-").
SEPARATOR_CHARS = frozenset(";&|(`{$-")
VERB_WORD = re.compile(r"(?<![\w./-])(?:bash|sh|source|\.)\s")
YAML_PREFIX = re.compile(r"^\s*(?:-\s+)?(?:[A-Za-z_][\w.-]*:\s+)?(?:[|>][-+]?\s*$)?")
COMMENT = re.compile(r"(?:^|(?<=\s))#.*$")
HEREDOC = re.compile(r"(?<!<)<<-?\s*(['\"]?)(?P<word>[A-Za-z_][A-Za-z0-9_]*)\1")
ASSIGNMENT = re.compile(r"^\s*(?:(?:local|readonly|export|declare(?:\s+-\w+)?)\s+)?(?P<name>[A-Za-z_][A-Za-z0-9_]*)=(?P<value>\S.*)$")
VARIABLE = re.compile(r"\$\{(?P<braced>[A-Za-z_][A-Za-z0-9_]*)\}|\$(?P<plain>[A-Za-z_][A-Za-z0-9_]*)")
SCRIPT_FOLDER = re.compile(r"\$\(dirname (?:-- )?(?:\$\{BASH_SOURCE\[0\]\}|\$0)\)|\$\{BASH_SOURCE\[0\]%/\*\}")
CHANGED_FOLDER = re.compile(r"\$\((?:CDPATH='' )?cd (?:-- )?(?P<inner>\S+) && pwd(?: -P)?\)")
SHELL_SHEBANG = re.compile(r"^#!.*\b(?:ba)?sh\b")


@dataclass(frozen=True)
class Call:
    """A call of file `target` (a path of the render, or None when it cannot be read) at `source`:`line`."""

    source: str
    line: int
    written: str
    target: str | None


def _project(name: str) -> Path:
    return rendered(EXAMPLES / COMBINATIONS[name][0])


def _shell_scripts(root: Path) -> list[str]:
    found: list[str] = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if not path.is_file() or {".git", "node_modules"} & set(relative.parts):
            continue
        if path.suffix in (".sh", ".bash"):
            found.append(relative.as_posix())
            continue
        with path.open("rb") as handle:
            first = handle.readline(200)
        if SHELL_SHEBANG.match(first.decode("utf-8", errors="replace")):
            found.append(relative.as_posix())
    return found


def _code_lines(text: str) -> list[tuple[int, str]]:
    """The lines of a shell text with their numbers, comments and here-documents removed."""
    kept: list[tuple[int, str]] = []
    terminator: str | None = None
    for number, line in enumerate(text.splitlines(), start=1):
        if terminator is not None:
            if line.strip() == terminator:
                terminator = None
            continue
        code = COMMENT.sub("", line)
        heredoc = HEREDOC.search(code)
        if heredoc is not None:
            terminator = heredoc.group("word")
        if code.strip():
            kept.append((number, code))
    return kept


def _assignments(lines: list[tuple[int, str]]) -> dict[str, str | None]:
    """The variables assigned in a file: the text of the value, or None when they are assigned twice."""
    values: dict[str, str | None] = {}
    for _, line in lines:
        match = ASSIGNMENT.match(line)
        if match is None:
            continue
        name, value = match.group("name"), match.group("value").strip().replace('"', "")
        values[name] = value if values.get(name, value) == value else None
    # The folder of the script without cd: here="${BASH_SOURCE[0]}", then
    # here="${here%/*}" in a case on the form of the path.
    text = "\n".join(line.replace('"', "") for _, line in lines)
    for name, value in list(values.items()):
        trimmed = r"(?<!\w)" + re.escape(name) + r"=\$\{" + re.escape(name) + r"%/\*\}"
        if value == "${BASH_SOURCE[0]}" and re.search(trimmed, text):
            values[name] = HERE
    return values


def _expand(text: str, assigned: dict[str, str | None], depth: int = 0) -> str | None:
    """`text` with the folder of the script and the known variables written out, or None."""
    if depth > 8:
        return None
    text = SCRIPT_FOLDER.sub(HERE, text.replace('"', ""))
    text = CHANGED_FOLDER.sub(lambda match: match.group("inner"), text)

    def variable(match: re.Match[str]) -> str:
        name = match.group("braced") or match.group("plain")
        value = assigned.get(name)
        if value is None:
            return "\0"
        expanded = _expand(value, assigned, depth + 1)
        return "\0" if expanded is None else expanded

    text = VARIABLE.sub(variable, text)
    if "\0" in text or re.search(r"[$`*?\[\]\s]", text.replace(HERE, "")):
        return None
    return text


def _resolve(written: str, script_folder: str, base: str, assigned: dict[str, str | None]) -> str | None:
    """The path of the render that `written` names, or None when it cannot be read or leaves the render."""
    expanded = _expand(written, assigned)
    if expanded is None or expanded.startswith("/"):
        return None
    if expanded.startswith(HERE):
        joined = posixpath.join(script_folder, expanded[len(HERE) :].lstrip("/"))
    elif HERE in expanded:
        return None
    else:
        joined = posixpath.join(base, expanded)
    resolved = posixpath.normpath(joined)
    if resolved == ".." or resolved.startswith("../"):
        return None
    return resolved


def _first_argument(rest: str) -> str | None:
    """The first word after the verb that is not an option, or None for `-c` and for nothing."""
    depth = 0
    quote = ""
    word = ""
    words: list[str] = []
    for char in rest:
        if quote:
            word += char
            if char == quote and depth == 0:
                quote = ""
            elif char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
            continue
        if char in "\"'":
            quote = char
            word += char
        elif char == "(":
            depth += 1
            word += char
        elif char == ")" and depth > 0:
            depth -= 1
            word += char
        elif depth == 0 and (char.isspace() or char in ";|&)"):
            if word:
                words.append(word)
                word = ""
            if char in ";|&)":
                break
        else:
            word += char
    if word:
        words.append(word)
    for item in words:
        if item in ("-c", "-s"):
            return None
        if not item.startswith("-"):
            return item
    return None


def _code_positions(line: str) -> list[bool]:
    """For each character of a shell line, True when it is code and not the inside of a quoted string.

    The inside of single quotes is text. The inside of double quotes is text,
    except a command substitution `$(...)` written in them, which is code again.
    """
    flags: list[bool] = []
    stack: list[str] = ["code"]
    index = 0
    while index < len(line):
        char, state = line[index], stack[-1]
        if state == "sq":
            flags.append(False)
            if char == "'":
                stack.pop()
            index += 1
            continue
        if line.startswith("$(", index):
            flags.extend([True, True])
            stack.append("subshell")
            index += 2
            continue
        if state == "dq":
            flags.append(False)
            if char == "\\":
                flags.append(False)
                index += 1
            elif char == '"':
                stack.pop()
            index += 1
            continue
        flags.append(True)
        if char == "\\":
            flags.append(True)
            index += 1
        elif char == "'":
            stack.append("sq")
        elif char == '"':
            stack.append("dq")
        elif char == ")" and state == "subshell":
            stack.pop()
        index += 1
    return flags[: len(line)]


def _calls_in_lines(
    source: str, lines: list[tuple[int, str]], script_folder: str, base: str, assigned: dict[str, str | None]
) -> list[Call]:
    calls: list[Call] = []
    for number, line in lines:
        if VERB_WORD.search(line) is None:
            continue
        code = _code_positions(line)
        verbs_seen: set[int] = set()
        for start in [0] + [index for index, char in enumerate(line) if char in SEPARATOR_CHARS and code[index]]:
            match = CALL.match(line, start)
            if match is None or match.start("verb") in verbs_seen:
                continue
            # After "--" a wrapper runs a program: bash or sh, never the builtins
            # source and "." (and "-- ." is the path list of git).
            if line.startswith("--", start) and match.group("verb") in (".", "source"):
                continue
            verbs_seen.add(match.start("verb"))
            written = _first_argument(match.group("rest"))
            if written is None or written[0] in "<>" or "{{" in written:
                continue
            bare = written.replace('"', "").replace("'", "")
            # A word that names no path ("source of truth" in a sentence) is no call.
            if not ("/" in bare or bare.endswith((".sh", ".bash")) or bare.startswith("$")):
                continue
            calls.append(Call(source, number, bare, _resolve(written, script_folder, base, assigned)))
    return calls


def _yaml_lines(text: str) -> list[tuple[int, str]]:
    """The lines of a YAML text, comments removed and the list marker or key in front of a value dropped."""
    kept: list[tuple[int, str]] = []
    for number, line in enumerate(text.splitlines(), start=1):
        code = COMMENT.sub("", line)
        code = YAML_PREFIX.sub("", code, count=1).strip().strip("'\"")
        if code:
            kept.append((number, code))
    return kept


def _workflow_steps(text: str) -> list[tuple[str, str]]:
    """(run, working-directory) of each step of a workflow, in the order of the file."""
    document = yaml.safe_load(text) or {}
    top = ((document.get("defaults") or {}).get("run") or {}).get("working-directory", ".")
    steps: list[tuple[str, str]] = []
    for job in (document.get("jobs") or {}).values():
        if not isinstance(job, dict):
            continue
        default = ((job.get("defaults") or {}).get("run") or {}).get("working-directory", top)
        for step in job.get("steps") or []:
            if isinstance(step, dict) and isinstance(step.get("run"), str):
                steps.append((step["run"], str(step.get("working-directory", default))))
    return steps


def _workflow_calls(root: Path, source: str) -> list[Call]:
    text = (root / source).read_text(encoding="utf-8")
    file_lines = text.splitlines()
    cursor = 0
    calls: list[Call] = []
    for run, folder in _workflow_steps(text):
        numbered: list[tuple[int, str]] = []
        for _, code in _code_lines(run):
            stripped = code.strip()
            index = next((i for i in range(cursor, len(file_lines)) if stripped in file_lines[i]), None)
            if index is not None:
                cursor = index
            numbered.append(((index if index is not None else cursor) + 1, code))
        assigned = _assignments(numbered)
        calls.extend(_calls_in_lines(source, numbered, ".", posixpath.normpath(folder), assigned))
    return calls


def _task_files(root: Path) -> list[str]:
    names = ["Taskfile.yml", ".pre-commit-config.yaml"]
    for folder in ("local/tasks", "gcp/tasks"):
        names.extend(path.relative_to(root).as_posix() for path in sorted((root / folder).glob("*.yml")))
    return [name for name in names if (root / name).is_file()]


@lru_cache(maxsize=None)
def calls_of(root: Path) -> list[Call]:
    """Every call that the render writes, with its target when it can be read."""
    calls: list[Call] = []
    for source in _shell_scripts(root):
        lines = _code_lines((root / source).read_text(encoding="utf-8", errors="replace"))
        calls.extend(_calls_in_lines(source, lines, posixpath.dirname(source), ".", _assignments(lines)))
    for source in _task_files(root):
        lines = _yaml_lines((root / source).read_text(encoding="utf-8"))
        calls.extend(_calls_in_lines(source, lines, ".", ".", {}))
    for path in sorted((root / ".github" / "workflows").glob("*.y*ml")):
        calls.extend(_workflow_calls(root, path.relative_to(root).as_posix()))
    return calls


@pytest.mark.parametrize("name", ALL)
def test_every_call_leads_to_a_file_of_the_render(name: str) -> None:
    root = _project(name)

    absent = [
        f"{name}: {call.source}:{call.line} calls {call.target}, absent from the render"
        for call in calls_of(root)
        if call.target is not None and not (root / call.target).is_file()
    ]

    assert absent == [], "\n".join(absent)


def _callers_reach(scan_scripts: set[str], calls: list[Call]) -> set[str]:
    """The scripts of tests/scan/ called from outside it, or from one of them that is."""
    reached: set[str] = set()
    changed = True
    while changed:
        changed = False
        for call in calls:
            if call.target in scan_scripts and call.target not in reached and call.source != call.target:
                if call.source not in scan_scripts or call.source in reached:
                    reached.add(call.target)
                    changed = True
    return reached


@pytest.mark.parametrize("name", ALL)
def test_every_script_of_the_scan_has_a_caller(name: str) -> None:
    root = _project(name)
    scan_scripts = {script for script in _shell_scripts(root) if script.startswith(SCAN_FOLDER)}

    reached = _callers_reach(scan_scripts, calls_of(root))

    orphans = [f"{name}: {script} has no caller in the render" for script in sorted(scan_scripts - reached)]
    assert orphans == [], "\n".join(orphans)


@pytest.mark.parametrize("name", ALL)
def test_the_installer_offers_kind_only_with_the_local_target(name: str, tmp_path: Path) -> None:
    root = _project(name)
    usage = next(line for line in (root / INSTALLER).read_text(encoding="utf-8").splitlines() if line.startswith("# Usage:"))
    if "local" in COMBINATIONS[name][1]:
        assert "|kind|" in usage, usage
        return

    # No network: an unknown tool is refused before anything is downloaded.
    done = subprocess.run(
        ["bash", INSTALLER, str(tmp_path / "tools"), "kind"],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert "kind" not in usage, usage
    assert done.returncode == 1 and "unknown tool kind" in done.stderr, done.stdout + done.stderr


@pytest.mark.parametrize("name", ALL)
def test_no_script_reads_a_variable_that_is_never_assigned(name: str) -> None:
    binary = shutil.which("shellcheck")
    if binary is None and os.environ.get(TOOLS_REQUIRED) != "1":
        pytest.skip("shellcheck is not on the PATH; the static part of the matrix sets CELIAN_MATRIX_TOOLS=1 and needs it")
    assert binary is not None, f"{TOOLS_REQUIRED}=1 and shellcheck is not on the PATH"
    root = _project(name)
    scripts = _shell_scripts(root)

    done = subprocess.run(
        [binary, "--format=gcc", "--include=SC2154", *scripts],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=SHELLCHECK_TIMEOUT_SECONDS,
        check=False,
    )

    findings = [f"{name}: {line}" for line in done.stdout.splitlines() if line.strip()]
    assert done.returncode in (0, 1), done.stderr
    assert findings == [], "\n".join(findings)


def test_a_call_is_read_in_the_position_of_a_command_only() -> None:
    lines = [
        (1, 'bash "$here/lib/a.sh" --flag'),
        (2, '  fail "local/scripts/x.sh does not source lib/pull-wait.sh"'),
        (3, '. "$(dirname -- "${BASH_SOURCE[0]}")/lib/b.sh"'),
        (4, 'out="$(bash tests/scan/c.sh lite)" || exit 1'),
        (5, "bash local/scripts/steps.sh run up -- bash local/scripts/d.sh up '{{.PORT}}'"),
        (6, 'bash -c "echo hi"'),
        (7, 'bash "$RUNNER_TEMP/tools/e.sh"'),
        (8, 'bash "$root/../../f.sh"'),
        (9, 'LC_ALL=C bash "$scan" --sbom-dir x lite'),
        (10, r'n="$(grep -n "^ *- bash local/a/\(steps.sh run c -- bash local/a/\)\{0,1\}c.sh up" f)"'),
        (11, "files=\"$(git ls-files -- . ':(exclude)gcp/policy/testdata')\""),
        (12, "printf '%s\\n' 'then bash tests/x.sh'"),
        (13, 'bash $(dirname $0)/lib/c.sh'),
    ]
    assigned = {
        "here": "$(CDPATH='' cd -- $(dirname -- ${BASH_SOURCE[0]}) && pwd)",
        "root": "$(CDPATH='' cd -- $(dirname -- ${BASH_SOURCE[0]})/../.. && pwd)",
        "scan": "tests/scan/g.sh",
    }

    calls = _calls_in_lines("tests/static/s99.sh", lines, "tests/static", ".", assigned)

    assert [(call.line, call.target) for call in calls] == [
        (1, "tests/static/lib/a.sh"),
        (3, "tests/static/lib/b.sh"),
        (4, "tests/scan/c.sh"),
        (5, "local/scripts/steps.sh"),
        (5, "local/scripts/d.sh"),
        (7, None),
        (8, None),
        (9, "tests/scan/g.sh"),
        (13, "tests/static/lib/c.sh"),
    ]


def test_a_scan_script_called_only_by_an_orphan_is_an_orphan() -> None:
    scan = {"tests/scan/a.sh", "tests/scan/b.sh", "tests/scan/c.sh"}
    calls = [
        Call("tests/scan/a.sh", 1, "", "tests/scan/b.sh"),
        Call(".github/workflows/x.yml", 1, "", "tests/scan/c.sh"),
        Call("tests/scan/c.sh", 1, "", "tests/scan/c.sh"),
    ]

    assert _callers_reach(scan, calls) == {"tests/scan/c.sh"}
