"""The code of the CLI runs no cloud tool, opens no connection and reads no secret (spec 002, T057; FR-018; principles IX and X; SC-010).

The checks walk the syntax tree of every module of `apps/cli/src/celian`. They look
at code, not at comments or docstrings. What the walk cannot see (a write
through a library) is caught by a run: the files around the destination do not
change.
"""

from __future__ import annotations

import ast
import os
import re
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from celian import generate as generate_module
from generate_testing import make_blueprint, request

SOURCES = Path(__file__).resolve().parents[2] / "apps" / "cli" / "src" / "celian"
MODULES = sorted(SOURCES.glob("*.py"))

# gh joins the list (verdict of [SECU] of 2026-12-05, RS-07, point 4): the CLI never runs it.
CLOUD_TOOLS = re.compile(r"\b(tofu|terraform|gcloud|kubectl|docker|gh)\b", re.IGNORECASE)
NETWORK_MODULES = frozenset(
    {"socket", "ssl", "urllib", "http", "requests", "httpx", "aiohttp", "ftplib", "smtplib"}
    | {"telnetlib", "xmlrpc", "websockets", "asyncio", "socketserver", "imaplib", "poplib"}
)
# `celian web` (lot 8 of phase 5, 2026-12-08): web_server.py alone imports
# http.server, to serve the page on the loopback; it opens no connection
# (test_the_local_server_binds_the_loopback_alone). Same rule as QUOTING_ONLY:
# a change of this set changes this test in the same diff.
LOCAL_SERVER = frozenset({("web_server.py", "http.server")})
SECRET_NAME = re.compile(
    r"secret|token|passw|credential|api[_-]?key|private|auth|cookie|session", re.IGNORECASE
)
PROCESS_CALLS = frozenset({"run", "Popen", "call", "check_call", "check_output", "getoutput"})
# Refused by prefix: execve, execvpe, execlp, posix_spawn and forkpty fall under it too.
OS_PROCESS_PREFIXES = ("system", "popen", "exec", "spawn", "posix_spawn", "fork")
# update.py writes the lock and renders N in a temporary folder (spec 003, T018).
# answers.py writes the answers file of the session and the spec (spec 004, T008).
# adr_project.py writes the factual part of the ADR of a project (spec 004, T010).
# project_tree.py writes the tree of the render, toolrun.py the logs of a check, and
# project_check.py the state of the loop, all under .git/celian/ (spec 004, T013).
# answer_file.py removes the file of a free answer once read (spec 004, S39-2).
WRITING_MODULES = frozenset(
    {"generate.py", "copier_run.py", "update.py", "answers.py", "adr_project.py"}
    | {"project_tree.py", "toolrun.py", "project_check.py", "answer_file.py"}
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
                if name.split(".")[0] in NETWORK_MODULES and (path.name, name) not in LOCAL_SERVER
            )
    assert not found, found


def test_the_local_server_binds_the_loopback_alone() -> None:
    """The one exception to the rule above: `celian web` listens, it opens no connection."""
    tree = _tree(SOURCES / "web_server.py")
    bound = [
        node.value.value
        for node in tree.body
        if isinstance(node, ast.Assign)
        and [getattr(target, "id", None) for target in node.targets] == ["LOOPBACK"]
        and isinstance(node.value, ast.Constant)
    ]

    assert bound == ["127.0.0.1"]


def _is_subprocess_use(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id == "subprocess"
    )


# The rule "the CLI starts git alone" became "git and the entries of a closed
# table" (verdict of [SECU] of 2026-12-05, RS-07, points 1 and 4). The two
# tests below replace test_the_only_process_the_code_starts_is_git.
PROCESS_MODULES = frozenset({"gitrun.py", "toolrun.py"})
REFUSED_MODULES = frozenset({"pty", "pexpect", "multiprocessing", "ctypes", "shlex"})
# Two exceptions, with shlex.quote and nothing else of shlex: update.py quotes a
# path in the `git restore` command it prints for the user (spec 003, T018;
# E33-9), and tool_install.py the paths of the install line that doctor prints
# (E43-1).
QUOTING_ONLY = frozenset({("update.py", "shlex"), ("tool_install.py", "shlex")})
GIT_FUNCTIONS = frozenset({"run_git", "git_says_yes"})
GIT_SUBCOMMANDS = frozenset(
    {"rev-parse", "init", "show", "ls-tree", "merge-base", "diff", "hash-object", "status"}
    | {"add", "write-tree", "config"}
)
CONFIG_READS = frozenset({"--get", "--get-regexp", "--list"})
REFUSED_KEYWORDS = frozenset({"shell", "executable", "preexec_fn"})
# Copy of the table of the verdict, point 1. A change of a command changes this
# test in the same diff, which [SECU] reads (T020).
VERDICT_COMMANDS = {
    "hooks": ("pre-commit", "run", "--all-files", "--show-diff-on-failure"),
    "hooks-agent": ("pre-commit", "run", "--show-diff-on-failure", "--files"),
    "static": ("task", "-x", "check"),
    "test": ("task", "-x", "test"),
    "up": ("task", "-x", "up"),
    "hooks-install": ("pre-commit", "install", "--overwrite"),
    "commit": (
        "git",
        "commit",
        "-q",
        "-m",
        "chore: generate the project from the CELIAN blueprint",
    ),
}
# The variables a tool of the table may receive (verdict, point 2d), plus the
# two the CLI sets.
ALLOWED_ENVIRONMENT = frozenset(
    {"PATH", "HOME", "USER", "LOGNAME", "TMPDIR", "LANG", "LC_ALL", "LC_CTYPE"}
    | {"DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG"}
    | {"HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "no_proxy"}
    | {"XDG_CACHE_HOME", "PRE_COMMIT_HOME", "GIT_TERMINAL_PROMPT", "NO_COLOR"}
)
TRAPS = {
    "SKIP": "betterleaks,markdownlint-cli2",
    "BASH_ENV": "/nonexistent/bash-env.sh",
    "NODE_OPTIONS": "--require /nonexistent/hook.js",
    "TASK_DRY": "true",
    "PROFILE": "standard",
    "GIT_CONFIG_COUNT": "1",
    "GIT_CONFIG_KEY_0": "core.hooksPath",
    "GIT_CONFIG_VALUE_0": "/dev/null",
    "COPIER_SETTINGS_PATH": "/nonexistent/copier.yml",
    "GH_TOKEN": "trap-value-gh",
    "GOOGLE_APPLICATION_CREDENTIALS": "/nonexistent/key.json",
    "PYTHONPATH": "/nonexistent/python",
}
# The sockets of the signing agents: the `commit` entry alone receives them
# (decision of the DSI of 2026-12-05, RS-07, point 5; spec 004, T014).
SIGNING_AGENTS = {
    "SSH_AUTH_SOCK": "/nonexistent/agent.sock",
    "GPG_AGENT_INFO": "/nonexistent/S.gpg-agent:0:1",
}
# The one read of a name that evokes a secret: a socket path, not a secret,
# read by toolrun.py for the `commit` entry (E33-13, E34-4).
ALLOWED_SECRET_NAMES = frozenset({("toolrun.py", "SSH_AUTH_SOCK")})


def _import_problems(path: Path, tree: ast.Module) -> list[str]:
    problems = []
    for node in ast.walk(tree):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [alias.name.split(".")[0] for alias in node.names]
            # _quoting_problems follows the module by its own name (S43-6).
            problems.extend(
                f"{path.name}:{node.lineno}: imports {alias.name} as {alias.asname}"
                for alias in node.names
                if alias.asname and (path.name, alias.name.split(".")[0]) in QUOTING_ONLY
            )
        elif isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module.split(".")[0]]
            if names[0] == "subprocess":
                problems.append(f"{path.name}:{node.lineno}: from subprocess import")
        for name in names:
            quotes_only = (path.name, name) in QUOTING_ONLY and isinstance(node, ast.Import)
            if name in REFUSED_MODULES and not quotes_only:
                problems.append(f"{path.name}:{node.lineno}: imports {name}")
            if name == "subprocess" and path.name not in PROCESS_MODULES:
                problems.append(f"{path.name}:{node.lineno}: imports subprocess")
    return problems


def _quoting_problems(path: Path, tree: ast.Module) -> list[str]:
    """In the modules of QUOTING_ONLY, the module is used for its `quote` alone.

    Each use of the name must be the value of a `.quote` attribute: bound to
    another name, passed to getattr or put in a list, the module escaped the
    check of its attributes (S47-10).
    """
    modules = {module for name, module in QUOTING_ONLY if name == path.name}
    quoted = {
        id(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute) and node.attr == "quote"
    }
    return [
        f"{path.name}:{node.lineno}: {node.id} used outside {node.id}.quote"
        for node in ast.walk(tree)
        if isinstance(node, ast.Name) and node.id in modules and id(node) not in quoted
    ]


def _os_problems(path: Path, tree: ast.Module) -> list[str]:
    return [
        f"{path.name}:{node.lineno}: os.{node.attr}"
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id == "os"
        and node.attr.startswith(OS_PROCESS_PREFIXES)
    ]


def _constants(nodes: list[ast.expr]) -> list[str]:
    return [node.value for node in nodes if isinstance(node, ast.Constant) and isinstance(node.value, str)]


def _git_call_problems(path: Path, tree: ast.Module) -> list[str]:
    problems = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)
        if name not in GIT_FUNCTIONS:
            continue
        where = f"{path.name}:{node.lineno}"
        words = _constants(node.args[1:])
        first = node.args[1] if len(node.args) > 1 else None
        if not (isinstance(first, ast.Constant) and first.value in GIT_SUBCOMMANDS):
            problems.append(f"{where}: git subcommand outside the closed list")
            continue
        if first.value == "config" and not CONFIG_READS & set(words):
            problems.append(f"{where}: git config that does not read")
        if first.value == "add" and "-A" not in words:
            problems.append(f"{where}: git add without -A")
    return problems


def _subprocess_calls(tree: ast.Module) -> list[ast.Call]:
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and _is_subprocess_use(node.func)
        and node.func.attr in PROCESS_CALLS  # type: ignore[attr-defined]
    ]


def _gitrun_problems(tree: ast.Module) -> list[str]:
    problems = []
    for call in _subprocess_calls(tree):
        first = call.args[0] if call.args else None
        is_git = (
            isinstance(first, ast.List | ast.Tuple)
            and bool(first.elts)
            and isinstance(first.elts[0], ast.Constant)
            and first.elts[0].value == "git"
        )
        if not is_git:
            problems.append(f"gitrun.py:{call.lineno}: a process other than git")
        problems.extend(
            f"gitrun.py:{call.lineno}: {keyword.arg}"
            for keyword in call.keywords
            if keyword.arg in REFUSED_KEYWORDS
        )
    return problems


def _keyword(call: ast.Call, name: str) -> ast.expr | None:
    return next((keyword.value for keyword in call.keywords if keyword.arg == name), None)


def _toolrun_problems(tree: ast.Module) -> list[str]:
    calls = _subprocess_calls(tree)
    if len(calls) != 1:
        return [f"toolrun.py: {len(calls)} process calls, one expected"]
    call = calls[0]
    problems = []
    argv = call.args[0] if call.args else None
    if not isinstance(argv, ast.List) or _constants(list(ast.walk(argv))):  # type: ignore[arg-type]
        problems.append("toolrun.py: the argv is not built from COMMANDS alone")
    elif not any(isinstance(node, ast.Name) and node.id == "COMMANDS" for node in ast.walk(argv)):
        problems.append("toolrun.py: the argv does not come from COMMANDS")
    for name in ("env", "cwd"):
        if _keyword(call, name) is None:
            problems.append(f"toolrun.py: {name}= missing")
    stdin = _keyword(call, "stdin")
    if not (isinstance(stdin, ast.Attribute) and stdin.attr == "DEVNULL"):
        problems.append("toolrun.py: stdin is not subprocess.DEVNULL")
    session = _keyword(call, "start_new_session")
    if not (isinstance(session, ast.Constant) and session.value is True):
        problems.append("toolrun.py: start_new_session=True missing")
    problems.extend(
        f"toolrun.py: {keyword.arg}" for keyword in call.keywords if keyword.arg in REFUSED_KEYWORDS
    )
    return problems


def _table_of(tree: ast.Module) -> object:
    for node in tree.body:
        target = node.target if isinstance(node, ast.AnnAssign) else None
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
        if isinstance(target, ast.Name) and target.id == "COMMANDS" and node.value is not None:  # type: ignore[union-attr]
            return ast.literal_eval(node.value)  # type: ignore[union-attr]
    return None


@pytest.mark.parametrize("source", ["import shlex as q\n", "import os, shlex as q\n"])
def test_the_quoting_modules_refuse_an_alias_of_shlex(source: str) -> None:
    # S43-6: under another name, shlex escaped the check of its `quote` alone.
    tree = ast.parse(source)

    problems = [*_import_problems(Path("update.py"), tree), *_quoting_problems(Path("update.py"), tree)]

    assert problems


@pytest.mark.parametrize(
    "source",
    [
        "import shlex\nq = shlex\nq.split('x')\n",
        "import shlex\nq, r = shlex, 1\n",
        "import shlex\nsplit = getattr(shlex, 'split')\n",
        "import shlex\nrun(shlex)\n",
        "import shlex\nmodules = [shlex]\n",
    ],
)
def test_the_quoting_modules_refuse_shlex_outside_its_quote(source: str) -> None:
    # S47-10: bound to another name, or passed as a value, shlex escaped the
    # check of its `quote` alone.
    tree = ast.parse(source)

    problems = [*_import_problems(Path("update.py"), tree), *_quoting_problems(Path("update.py"), tree)]

    assert problems


@pytest.mark.parametrize(
    "source",
    [
        "import shlex\nline = shlex.quote('x')\n",
        "import shlex\nwords = ' '.join(map(shlex.quote, ['a', 'b']))\n",
    ],
)
def test_the_quoting_modules_keep_shlex_quote(source: str) -> None:
    tree = ast.parse(source)

    problems = [*_import_problems(Path("update.py"), tree), *_quoting_problems(Path("update.py"), tree)]

    assert not problems


def test_only_process_starters_are_git_and_the_closed_table() -> None:
    names = {path.name for path in MODULES}
    assert PROCESS_MODULES <= names
    problems = []
    for path, tree in _each_module():
        problems.extend(_import_problems(path, tree))
        problems.extend(_quoting_problems(path, tree))
        problems.extend(_os_problems(path, tree))
        problems.extend(_git_call_problems(path, tree))
        if path.name == "gitrun.py":
            problems.extend(_gitrun_problems(tree))
        if path.name == "toolrun.py":
            problems.extend(_toolrun_problems(tree))
            if _table_of(tree) != VERDICT_COMMANDS:
                problems.append("toolrun.py: COMMANDS differs from the table of the verdict")
    assert not problems, problems


def test_only_process_runs_follow_the_table_with_a_clean_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from celian import project_check
    from check_testing import (
        ADR_PASSED,
        DEFAULT_BODIES,
        SHELL_ADDED,
        SPEC_MARKER,
        TOOLS,
        Bench,
        make_project,
        write_fake,
    )

    # The hand-made spec is not a full spec: adr-check answers 0 (check_testing.bench).
    monkeypatch.setattr(project_check, "adr_check_code", lambda root: (0, ADR_PASSED))
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    project = make_project(tmp_path, home, local=True)
    (project / "docs" / "adr" / "0002-cache.md").write_text("# ADR 0002\n", encoding="utf-8")
    fakes, records = tmp_path / "bin", tmp_path / "records"
    fakes.mkdir()
    records.mkdir()
    for name in TOOLS:
        write_fake(fakes, records, name, DEFAULT_BODIES[name])
    for key, value in {**TRAPS, **SIGNING_AGENTS}.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "elsewhere" / ".git"))
    monkeypatch.setenv("PATH", os.pathsep.join(["", ".", str(fakes)]))
    bench = Bench(tmp_path, project, fakes, records, home)

    code = project_check.check_project(project).code

    assert code == 0
    tools = bench.tool_calls()
    assert [(call.tool, call.argv) for call in tools] == [
        ("pre-commit", (*VERDICT_COMMANDS["hooks-agent"][1:], "docs/adr/0002-cache.md")),
        ("pre-commit", VERDICT_COMMANDS["hooks"][1:]),
        ("task", VERDICT_COMMANDS["static"][1:]),
        ("task", VERDICT_COMMANDS["test"][1:]),
        ("task", VERDICT_COMMANDS["up"][1:]),
    ]
    everything = bench.calls()
    assert any(call.tool == "git" for call in everything)
    for call in everything:
        launched = Path(call.launched)
        assert launched.is_absolute() and launched.parent == fakes, call
        assert call.cwd == str(project.resolve()), call
        assert SPEC_MARKER not in " ".join(call.argv), call
        keys = set(call.env) - SHELL_ADDED
        assert not keys & {*TRAPS, *SIGNING_AGENTS, "GIT_DIR"}, call
        assert all(Path(entry).is_absolute() for entry in call.env["PATH"].split(os.pathsep)), call
        if call.tool == "git":
            assert keys <= {"PATH", "HOME"}, call
        else:
            assert keys <= ALLOWED_ENVIRONMENT, call
            assert (call.env["GIT_TERMINAL_PROMPT"], call.env["NO_COLOR"]) == ("0", "1"), call


def test_commit_runs_follow_the_table_and_alone_gets_the_signing_agents(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`celian commit` (spec 004, T014): the same rules as `check`, plus the agents for `commit`."""
    from celian import project_check
    from check_testing import (
        ADR_PASSED,
        DEFAULT_BODIES,
        SHELL_ADDED,
        SPEC_MARKER,
        TOOLS,
        Bench,
        make_project,
        write_fake,
        write_identity,
    )

    monkeypatch.setattr(project_check, "adr_check_code", lambda root: (0, ADR_PASSED))
    home = tmp_path / "home"
    home.mkdir()
    write_identity(home)
    monkeypatch.setenv("HOME", str(home))
    project = make_project(tmp_path, home, local=True)
    fakes, records = tmp_path / "bin", tmp_path / "records"
    fakes.mkdir()
    records.mkdir()
    for name in TOOLS:
        write_fake(fakes, records, name, DEFAULT_BODIES[name])
    monkeypatch.setenv("PATH", str(fakes))
    assert project_check.check_project(project).code == 0
    shutil.rmtree(records)
    records.mkdir()
    for key, value in {**TRAPS, **SIGNING_AGENTS}.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "elsewhere" / ".git"))
    monkeypatch.setenv("PATH", os.pathsep.join(["", ".", str(fakes)]))
    bench = Bench(tmp_path, project, fakes, records, home)
    from celian.commit import commit_project

    code = commit_project(project).code

    assert code == 0
    everything = bench.calls()
    committing = [call for call in everything if call.tool == "git" and call.argv[:1] == ("commit",)]
    assert [(call.tool, call.argv) for call in everything if call.tool == "pre-commit"] == [
        ("pre-commit", VERDICT_COMMANDS["hooks-install"][1:])
    ]
    assert [call.argv for call in committing] == [VERDICT_COMMANDS["commit"][1:]]
    for call in everything:
        launched = Path(call.launched)
        assert launched.is_absolute() and launched.parent == fakes, call
        assert call.cwd == str(project.resolve()), call
        assert SPEC_MARKER not in " ".join(call.argv), call
        keys = set(call.env) - SHELL_ADDED
        assert not keys & {*TRAPS, "GIT_DIR"}, call
        if call in committing:
            assert keys <= ALLOWED_ENVIRONMENT | set(SIGNING_AGENTS), call
            assert {key: call.env[key] for key in SIGNING_AGENTS} == SIGNING_AGENTS, call
        elif call.tool == "git":
            assert keys <= {"PATH", "HOME"}, call
        else:
            assert keys <= ALLOWED_ENVIRONMENT, call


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
    if SECRET_NAME.search(key) and (path.name, key) not in ALLOWED_SECRET_NAMES:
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
