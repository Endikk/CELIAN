"""The code of the CLI runs no cloud tool, opens no connection and reads no secret (spec 002, T057; FR-018; principles IX and X; SC-010).

The checks walk the syntax tree of every module of `cli/src/celian`. They look
at code, not at comments or docstrings. What the walk cannot see (a write
through a library) is caught by a run: the files around the destination do not
change.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from celian import generate as generate_module
from generate_testing import make_blueprint, request

SOURCES = Path(__file__).resolve().parents[2] / "cli" / "src" / "celian"
MODULES = sorted(SOURCES.glob("*.py"))

CLOUD_TOOLS = re.compile(r"\b(tofu|terraform|gcloud|kubectl|docker)\b", re.IGNORECASE)
NETWORK_MODULES = frozenset(
    {"socket", "ssl", "urllib", "http", "requests", "httpx", "aiohttp", "ftplib", "smtplib"}
    | {"telnetlib", "xmlrpc", "websockets", "asyncio", "socketserver", "imaplib", "poplib"}
)
SECRET_NAME = re.compile(
    r"secret|token|passw|credential|api[_-]?key|private|auth|cookie|session", re.IGNORECASE
)
PROCESS_CALLS = frozenset({"run", "Popen", "call", "check_call", "check_output", "getoutput"})
OS_PROCESS = frozenset({"system", "popen", "execv", "execvp", "execl", "spawnl", "spawnv", "fork"})
# update.py writes the lock and renders N in a temporary folder (spec 003, T018).
# answers.py writes the answers file of the session and the spec (spec 004, T008).
# adr_project.py writes the factual part of the ADR of a project (spec 004, T010).
WRITING_MODULES = frozenset(
    {"generate.py", "copier_run.py", "update.py", "answers.py", "adr_project.py"}
)
WRITING_METHODS = frozenset(
    {"write_text", "write_bytes", "mkdir", "rename", "replace", "unlink", "rmdir", "touch"}
    | {"symlink_to", "hardlink_to", "chmod"}
)
WRITING_FUNCTIONS = frozenset(
    {"copy", "copy2", "copyfile", "copytree", "move", "rmtree", "mkdtemp", "mkstemp"}
    | {"makedirs", "remove", "TemporaryDirectory", "NamedTemporaryFile"}
)


def _tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _docstrings(tree: ast.Module) -> set[int]:
    found: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                found.add(id(first.value))
    return found


def _parents(tree: ast.Module) -> dict[int, ast.AST]:
    return {id(child): parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}


def _each_module() -> Iterator[tuple[Path, ast.Module]]:
    for path in MODULES:
        yield path, _tree(path)


def test_the_modules_are_found() -> None:
    names = {path.name for path in MODULES}

    assert {"generate.py", "guards.py", "copier_run.py", "validate.py", "update.py"} <= names
    assert "git_context.py" in names


def test_no_cloud_tool_is_named_in_the_code() -> None:
    found = []
    for path, tree in _each_module():
        skip = _docstrings(tree)
        for node in ast.walk(tree):
            text = None
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                text = None if id(node) in skip else node.value
            elif isinstance(node, ast.Name):
                text = node.id
            elif isinstance(node, ast.Attribute):
                text = node.attr
            elif isinstance(node, ast.alias):
                text = node.name
            if text and CLOUD_TOOLS.search(text):
                found.append(f"{path.name}:{getattr(node, 'lineno', 0)}: {text!r}")
    assert not found, found


def test_no_network_module_is_imported() -> None:
    found = []
    for path, tree in _each_module():
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            found.extend(
                f"{path.name}:{node.lineno}: {name}"
                for name in names
                if name.split(".")[0] in NETWORK_MODULES
            )
    assert not found, found


def _is_subprocess_use(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id == "subprocess"
    )


def test_the_only_process_the_code_starts_is_git() -> None:
    problems = []
    for path, tree in _each_module():
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == "subprocess":
                problems.append(f"{path.name}:{node.lineno}: from subprocess import")
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                if node.value.id == "os" and node.attr in OS_PROCESS:
                    problems.append(f"{path.name}:{node.lineno}: os.{node.attr}")
            if not isinstance(node, ast.Call) or not _is_subprocess_use(node.func):
                continue
            first = node.args[0] if node.args else None
            is_git = (
                isinstance(first, ast.List | ast.Tuple)
                and bool(first.elts)
                and isinstance(first.elts[0], ast.Constant)
                and first.elts[0].value == "git"
            )
            if not is_git:
                problems.append(f"{path.name}:{node.lineno}: a process other than git")
            if any(keyword.arg == "shell" for keyword in node.keywords):
                problems.append(f"{path.name}:{node.lineno}: shell")
    assert not problems, problems


def _environ_problems(path: Path, tree: ast.Module) -> list[str]:
    parents = _parents(tree)
    problems = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "os":
            problems.extend(
                f"{path.name}:{node.lineno}: from os import {alias.name}"
                for alias in node.names
                if alias.name in {"environ", "getenv"}
            )
        is_os = isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
        if not is_os or node.value.id != "os" or node.attr not in {"environ", "getenv"}:  # type: ignore[union-attr]
            continue
        problems.extend(_one_environ_use(path, node, parents))  # type: ignore[arg-type]
    return problems


def _constant_key(node: ast.AST | None) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _one_environ_use(path: Path, node: ast.Attribute, parents: dict[int, ast.AST]) -> list[str]:
    where = f"{path.name}:{node.lineno}"
    parent = parents[id(node)]
    key: str | None = None
    if node.attr == "getenv" and isinstance(parent, ast.Call) and parent.func is node:
        key = _constant_key(parent.args[0] if parent.args else None)
    elif isinstance(parent, ast.Subscript) and parent.value is node:
        key = _constant_key(parent.slice)
    elif isinstance(parent, ast.Compare):
        key = _constant_key(parent.left)
    elif isinstance(parent, ast.Attribute) and parent.attr in {"get", "pop"}:
        call = parents.get(id(parent))
        if isinstance(call, ast.Call) and call.func is parent:
            key = _constant_key(call.args[0] if call.args else None)
    if key is None:
        return [f"{where}: the environment is read other than by a constant name"]
    if SECRET_NAME.search(key):
        return [f"{where}: reads {key}, a name that evokes a secret"]
    return []


def test_no_environment_variable_that_evokes_a_secret_is_read() -> None:
    problems = []
    for path, tree in _each_module():
        problems.extend(_environ_problems(path, tree))
    assert not problems, problems


def _opens_for_writing(node: ast.Call) -> bool:
    mode = None
    if len(node.args) > 1:
        mode = _constant_key(node.args[1])
    for keyword in node.keywords:
        if keyword.arg == "mode":
            mode = _constant_key(keyword.value)
    return mode is not None and any(flag in mode for flag in "wax+")


def _writes(tree: ast.Module) -> list[int]:
    lines = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Attribute) and (
            func.attr in WRITING_METHODS or func.attr in WRITING_FUNCTIONS
        ):
            lines.append(node.lineno)
        elif isinstance(func, ast.Name) and func.id == "open" and _opens_for_writing(node):
            lines.append(node.lineno)
        elif isinstance(func, ast.Attribute) and func.attr == "open" and _opens_for_writing(node):
            lines.append(node.lineno)
    return lines


def test_only_the_generation_modules_write_files() -> None:
    found = []
    for path, tree in _each_module():
        if path.name in WRITING_MODULES:
            continue
        found.extend(f"{path.name}:{line}" for line in _writes(tree))
    assert not found, found


@pytest.mark.usefixtures("isolated_environment")
def test_a_run_leaves_the_surroundings_alone(tmp_path: Path) -> None:
    blueprint = make_blueprint(tmp_path / "work")
    shared = tmp_path / "parent"
    shared.mkdir()
    (shared / "neighbour.txt").write_text("keep\n", encoding="utf-8")
    before = {p.relative_to(tmp_path): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}

    code = generate_module.generate(request(blueprint, shared / "out"))

    assert code == 0
    after = {
        p.relative_to(tmp_path): p.read_bytes()
        for p in tmp_path.rglob("*")
        if p.is_file() and (shared / "out") not in p.parents and ".git" not in p.parts
    }
    stable = {k: v for k, v in before.items() if ".git" not in k.parts}
    assert after == stable
    assert sorted(child.name for child in shared.iterdir()) == ["neighbour.txt", "out"]
