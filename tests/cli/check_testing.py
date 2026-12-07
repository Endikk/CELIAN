"""Builders shared by the `celian check` and `celian commit` tests (spec 004, T012, T014; RS-07, verdict of [SECU]).

A rendered project is made by hand: a few files, `git init`, then the tree of
the render recorded the way `celian generate` records it. The tools are fakes:
shell scripts in a folder of the test that note their arguments, their working
folder, the path that started them and their environment, then do what the
test asks. No real `task` or `pre-commit` runs on the machine. The fake `git`
notes its call, then hands over to the real Git by its absolute path.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

import pytest

REAL_GIT = shutil.which("git") or "/usr/bin/git"
# Written into the name and the description of the spec: no argv may carry it
# (verdict of [SECU], point 2b: no argument comes from the interview).
SPEC_MARKER = "zz-interview-marker-7f3a"
TOOLS = ("task", "pre-commit", "git")
# Added by the shell of a fake to its own environment, not passed by the CLI.
SHELL_ADDED = frozenset({"PWD", "OLDPWD", "SHLVL", "_", "__CF_USER_TEXT_ENCODING"})
# The task fake prints this line when `up` passes its preflight step
# (local/scripts/steps.sh of the rendered project).
PREFLIGHT_DONE = "Step preflight: 1 s."
# What the stand-in of `celian adr-check` prints when every ADR matches.
ADR_PASSED = "ok: project: 2 ADR match the spec and the catalog\n"

RENDER = {
    # .DS_Store is ignored, as in the golden repo; Thumbs.db is not.
    ".gitignore": ".DS_Store\n.env\n.env.*\n.task/\nnode_modules/\n",
    "celian.spec.yaml": (
        f"schema_version: 1\nname: {SPEC_MARKER}\ndescription: {SPEC_MARKER} of the interview\n"
    ),
    "celian.lock.yaml": "blueprint_sha: " + "0" * 40 + "\n",
    "Taskfile.yml": "version: '3'\n",
    "README.md": "# project\n",
    "docs/adr/0001-database.md": "# ADR 0001\n",
    "src/app.txt": "example of the blueprint\n",
}
LOCAL_RENDER = {"local/README.md": "# local layer\n"}

FAKE = """\
#!/bin/sh
records='{records}'
i=0
while ! /bin/mkdir "$records/$i" 2>/dev/null; do i=$((i + 1)); done
out="$records/$i"
printf '%s\\n' '{name}' > "$out/tool"
printf '%s\\n' "$0" > "$out/launched"
pwd -P > "$out/cwd"
for arg in "$@"; do printf '%s\\n' "$arg"; done > "$out/argv"
/usr/bin/env > "$out/env"
{body}
"""
DEFAULT_BODIES = {
    "git": "exec '{git}' \"$@\"",
    "pre-commit": "'{git}' ls-files > \"$out/index\"\nexit 0",
    "task": f'if [ "$2" = up ]; then echo "{PREFLIGHT_DONE}"; fi\nexit 0',
}


@dataclass(frozen=True)
class Call:
    """One run of a fake: what it received."""

    tool: str
    argv: tuple[str, ...]
    cwd: str
    launched: str
    env: Mapping[str, str]
    index: tuple[str, ...]


@dataclass(frozen=True)
class Bench:
    """A rendered project, the folder of the fakes and the folder of their records."""

    root: Path
    project: Path
    bin: Path
    records: Path
    home: Path

    def calls(self, *tools: str) -> list[Call]:
        found = [_read_call(folder) for folder in _record_folders(self.records)]
        return [call for call in found if not tools or call.tool in tools]

    def tool_calls(self) -> list[Call]:
        return self.calls("task", "pre-commit")

    def fake(self, name: str, body: str) -> None:
        write_fake(self.bin, self.records, name, body)

    def remove_fake(self, name: str) -> None:
        (self.bin / name).unlink()

    def write(self, relative: str, text: str) -> None:
        target = self.project / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def state(self) -> Path:
        return self.project / ".git" / "celian"


def _record_folders(records: Path) -> list[Path]:
    return sorted((p for p in records.iterdir() if p.is_dir()), key=lambda p: int(p.name))


def _lines(path: Path) -> tuple[str, ...]:
    if not path.exists():
        return ()
    return tuple(path.read_text(encoding="utf-8").splitlines())


def _read_call(folder: Path) -> Call:
    env: dict[str, str] = {}
    for line in _lines(folder / "env"):
        key, sep, value = line.partition("=")
        if sep:
            env[key] = value
    return Call(
        tool=_lines(folder / "tool")[0],
        argv=_lines(folder / "argv"),
        cwd=_lines(folder / "cwd")[0],
        launched=_lines(folder / "launched")[0],
        env=env,
        index=_lines(folder / "index"),
    )


def write_fake(folder: Path, records: Path, name: str, body: str) -> Path:
    path = folder / name
    text = FAKE.format(records=records, name=name, body=body.replace("{git}", REAL_GIT))
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)
    return path


def task_body(fail: str = "", *, preflight: bool = True, output: str = "") -> str:
    """A task fake that fails with code 1 on the task named `fail` (check, test or up)."""
    lines = []
    if output:
        lines.append(output)
    if preflight:
        lines.append(f'if [ "$2" = up ]; then echo "{PREFLIGHT_DONE}"; fi')
    if fail:
        lines.append(f'if [ "$2" = {fail} ]; then echo "FAIL  S05  {fail}" >&2; exit 1; fi')
    lines.append("exit 0")
    return "\n".join(lines)


def hooks_body(*, fail_all: bool = False, fail_files: bool = False, touch: str = "") -> str:
    """A pre-commit fake: `--all-files` or `--files` fails on demand, may rewrite a file."""
    lines = ["'{git}' ls-files > \"$out/index\""]
    if touch:
        lines.append(f"printf '\\n' >> '{touch}'")
    if fail_all:
        lines.append('if [ "$2" = --all-files ]; then exit 1; fi')
    if fail_files:
        lines.append('if [ "$3" = --files ]; then echo "trailing whitespace" >&2; exit 1; fi')
    lines.append("exit 0")
    return "\n".join(lines)


def git(project: Path, home: Path, *args: str) -> str:
    """The real Git of the test, with a reduced environment of its own."""
    environment = {"PATH": os.environ.get("PATH", ""), "HOME": str(home), "GIT_CONFIG_NOSYSTEM": "1"}
    done = subprocess.run(
        [REAL_GIT, *args], cwd=project, env=environment, check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


def write_identity(home: Path) -> None:
    """The author of a commit, in the global config of the test HOME (`celian commit`).

    No automatic maintenance after the commit, as in conftest.isolated_environment:
    the `git` it would start is not a call of the CLI.
    """
    (home / ".gitconfig").write_text(
        "[user]\n\tname = trial\n\temail = trial@example.invalid\n"
        "[gc]\n\tauto = 0\n[maintenance]\n\tauto = false\n",
        encoding="utf-8",
    )


def make_project(root: Path, home: Path, *, local: bool = True) -> Path:
    from celian import project_tree

    project = root / "project"
    files = {**RENDER, **(LOCAL_RENDER if local else {})}
    for relative, text in files.items():
        target = project / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    git(project, home, "init", "-q", "-b", "main")
    project_tree.record_base_tree(project)
    return project


@pytest.fixture
def bench(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Bench]:
    """A project with every fake in place; the PATH holds the fakes alone.

    `adr-check` answers 0 by default: the hand-made spec of the bench is not a
    full spec, and the tests of the real command run it on their own.
    """
    from celian import project_check

    monkeypatch.setattr(project_check, "adr_check_code", lambda root: (0, ADR_PASSED))
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    project = make_project(tmp_path, home, local=True)
    folder = tmp_path / "bin"
    folder.mkdir()
    records = tmp_path / "records"
    records.mkdir()
    for name in TOOLS:
        write_fake(folder, records, name, DEFAULT_BODIES[name])
    monkeypatch.setenv("PATH", str(folder))
    yield Bench(tmp_path, project, folder, records, home)


def plant_common_dir(bench: Bench, *, as_link: bool = False) -> Path:
    """A `.git/commondir` that sends Git to a copy of `.git/` whose hook notes that it ran.

    "If this file exists, $GIT_COMMON_DIR [...] will be set to the path
    specified in this file", and `hooks`, `info` and `config` are then read
    there (<https://git-scm.com/docs/gitrepository-layout>, page of Git 2.49.0
    unchanged up to 2.56.1, read on 2026-12-07; S37-2). The hook
    `post-index-change` runs when Git writes the index, as `git add -A` does.
    `as_link` makes `.git/commondir` a link to a file that names the copy.
    Returns the file the hook creates when it runs.
    """
    common = bench.root / "common"
    shutil.copytree(bench.project / ".git", common, symlinks=True)
    marker = bench.root / "common-hook-ran"
    hook = common / "hooks" / "post-index-change"
    hook.write_text(f"#!/bin/sh\n: > '{marker}'\n", encoding="utf-8")
    hook.chmod(0o755)
    planted = bench.project / ".git" / "commondir"
    if as_link:
        named = bench.root / "commondir-target"
        named.write_text(f"{common}\n", encoding="utf-8")
        planted.symlink_to(named)
    else:
        planted.write_text(f"{common}\n", encoding="utf-8")
    return marker


def without_local(bench: Bench) -> Bench:
    """The same bench on a render that has no local/ layer."""
    shutil.rmtree(bench.project)
    project = make_project(bench.root, bench.home, local=False)
    return Bench(bench.root, project, bench.bin, bench.records, bench.home)
