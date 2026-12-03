"""A project rendered with the lite profile stays on the lite profile (spec 003, T002; FR-017, FR-002; D23, RS-02).

The renders come from the examples of schema/examples/valid, through the
helper of tests/blueprint that tests/matrix uses too: `local-lite` and
`both-lite` hold the lite profile alone; `local-standard` and `golden.yaml`
(the spec of the golden repo) hold both profiles. The golden repo itself is
read as it is committed.

(a) `bash local/scripts/preflight.sh profile`, with the fake engine of the
    preflight tests of the render (local/tests/preflight/fakes/) declaring
    15983 MiB, what a GitHub runner declares (research R1 of spec 003, Q2),
    prints `lite` in a lite render. In a render of the standard profile and in
    the golden repo, the choice by memory stays what it was: `standard` from
    3584 MiB, `lite` below.
(b) In a lite render, PROFILE=standard is refused with exit status 1, before
    any call to the engine, by a sentence that says the project holds the
    lite profile alone.
(c) Every command of the task files of a render (Taskfile.yml and
    local/tasks/*.yml) calls only scripts that the render holds, a command
    behind an `if:` included (research R3 of spec 003, 3.3), and every
    `task:` call names a task that the render defines.
(d) The workflows and the ruleset of a lite render neither run nor require
    e2e-standard or offline-standard, and no job sets the standard profile;
    those of a standard render keep them.

The preflight runs as local/tests/preflight/lib/harness.sh runs it: an empty
environment, a temporary HOME, and a PATH that holds bash, sleep and the fakes
alone, so that no real engine can answer.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml
from inventory_support import GOLDEN_ROOT, REPO_ROOT
from render import EXAMPLES, rendered

pytestmark = pytest.mark.usefixtures("isolated_environment")

LITE = {"local-lite": "local-lite.yaml", "both-lite": "both-lite.yaml"}
STANDARD = {"local-standard": "local-standard.yaml", "golden": "golden.yaml"}
GOLDEN = "golden-repo"
MIB = 1048576
RUNNER_MIB = 15983
BETWEEN_MIB = 2304
PREFLIGHT = "local/scripts/preflight.sh"
FAKES = "local/tests/preflight/fakes"
FAKE_TOOLS = ("docker", "kind", "kubectl", "uname", "openssl", "awk")
TIMEOUT_SECONDS = 60
ALONE = "lite profile alone"
TASK_FILES = ("Taskfile.yml", "local/tasks/*.yml")
STANDARD_JOBS = {"e2e-standard", "offline-standard"}
PROFILE_KEYS = {"PROFILE", "SCAN_PROFILE"}
WORKFLOWS = ".github/workflows"
RULESET = ".github/rulesets/main.json"
# A script call in a command: bash, sh, source or ".", at the start or after a
# separator, followed by a literal path to a .sh file. A path made of a
# variable is not read: the task files of the blueprint name each script.
SCRIPT_CALL = re.compile(r"(?:^|[\s;&|(`]|\$\()(?:bash|sh|source|\.)\s+['\"]?(?P<path>[\w.-]+(?:/[\w.-]+)*\.sh)\b")


def _root(name: str) -> Path:
    if name == GOLDEN:
        return REPO_ROOT / GOLDEN_ROOT
    return rendered(EXAMPLES / {**LITE, **STANDARD}[name])


# (a) and (b): the preflight of the render, against its own fakes.


def _sandbox(root: Path, folder: Path) -> Path:
    bin_dir = folder / "bin"
    bin_dir.mkdir()
    for tool in ("bash", "sleep"):
        found = shutil.which(tool)
        assert found, f"{tool} is not on PATH: the sandbox of the preflight needs it"
        (bin_dir / tool).symlink_to(found)
    for tool in FAKE_TOOLS:
        (bin_dir / tool).symlink_to(root / FAKES / tool)
    (folder / "home").mkdir()
    return bin_dir


def _preflight_logged(root: Path, folder: Path, *args: str, **env: str) -> tuple[subprocess.CompletedProcess[str], str]:
    """The run of the preflight, and the calls that the fakes logged."""
    bin_dir = _sandbox(root, folder)
    log = folder / "calls.log"
    log.touch()
    environment = {"HOME": str(folder / "home"), "PATH": str(bin_dir), "FAKE_LOG": str(log), **env}
    done = subprocess.run(
        [str(bin_dir / "bash"), str(root / PREFLIGHT), *args],
        cwd=folder,
        env=environment,
        capture_output=True,
        text=True,
        timeout=TIMEOUT_SECONDS,
        check=False,
    )
    return done, log.read_text(encoding="utf-8")


def _preflight(root: Path, folder: Path, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
    return _preflight_logged(root, folder, *args, **env)[0]


def _memory(mib: int) -> dict[str, str]:
    return {"FAKE_DOCKER_MEM_TOTAL": str(mib * MIB)}


def _shown(done: subprocess.CompletedProcess[str]) -> str:
    return f"exit status {done.returncode}\nstdout: {done.stdout!r}\nstderr: {done.stderr!r}"


@pytest.mark.parametrize("name", sorted(LITE))
def test_a_lite_render_retains_the_lite_profile_whatever_the_memory(name: str, tmp_path: Path) -> None:
    done = _preflight(_root(name), tmp_path, "profile", **_memory(RUNNER_MIB))
    assert done.returncode == 0, _shown(done)
    assert done.stdout == "lite\n", f"{name}: with {RUNNER_MIB} MiB declared: {_shown(done)}"


@pytest.mark.parametrize("name", sorted(LITE))
def test_a_lite_render_announces_why_it_retains_the_lite_profile(name: str, tmp_path: Path) -> None:
    done = _preflight(_root(name), tmp_path, **_memory(RUNNER_MIB))
    assert done.returncode == 0, _shown(done)
    assert "Profile: lite" in done.stdout, _shown(done)
    assert ALONE in done.stdout, _shown(done)
    assert "Profile: standard" not in done.stdout, _shown(done)


@pytest.mark.parametrize("name", [*sorted(STANDARD), GOLDEN])
@pytest.mark.parametrize(("mib", "expected"), [(RUNNER_MIB, "standard"), (BETWEEN_MIB, "lite")])
def test_a_standard_render_keeps_the_choice_by_memory(name: str, mib: int, expected: str, tmp_path: Path) -> None:
    done = _preflight(_root(name), tmp_path, "profile", **_memory(mib))
    assert done.returncode == 0, _shown(done)
    assert done.stdout == f"{expected}\n", f"{name}: with {mib} MiB declared: {_shown(done)}"


@pytest.mark.parametrize("args", [(), ("profile",)], ids=["checks", "profile"])
@pytest.mark.parametrize("name", sorted(LITE))
def test_a_lite_render_refuses_the_standard_profile_before_any_call(
    name: str, args: tuple[str, ...], tmp_path: Path
) -> None:
    done, calls = _preflight_logged(_root(name), tmp_path, *args, PROFILE="standard", **_memory(RUNNER_MIB))
    assert done.returncode == 1, _shown(done)
    assert done.stdout == "", _shown(done)
    assert "PROFILE=standard" in done.stderr, _shown(done)
    assert ALONE in done.stderr, _shown(done)
    assert calls == "", f"{name}: calls made before the refusal: {calls}"


@pytest.mark.parametrize("name", sorted(STANDARD))
def test_a_standard_render_still_accepts_the_standard_profile(name: str, tmp_path: Path) -> None:
    done = _preflight(_root(name), tmp_path, "profile", PROFILE="standard", **_memory(RUNNER_MIB))
    assert done.returncode == 0, _shown(done)
    assert done.stdout == "standard\n", _shown(done)


# (c): the task files call scripts and tasks that the render holds.


def _strings(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def script_calls(text: str) -> list[str]:
    """The literal script paths that a command calls."""
    return [match.group("path") for match in SCRIPT_CALL.finditer(text)]


def _task_files(root: Path) -> list[Path]:
    return sorted(path for pattern in TASK_FILES for path in root.glob(pattern) if path.is_file())


def missing_scripts(root: Path, files: list[Path]) -> list[str]:
    problems: list[str] = []
    for path in files:
        content = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        for text in _strings(content):
            for called in script_calls(text):
                if not (root / called).is_file():
                    problems.append(f"{path.relative_to(root)} calls {called}, absent from the render")
    return sorted(set(problems))


def _included(path: Path, content: dict[str, Any]) -> Iterator[tuple[str, Path]]:
    for name, entry in (content.get("includes") or {}).items():
        taskfile = entry if isinstance(entry, str) else entry["taskfile"]
        yield str(name), (path.parent / taskfile).resolve()


def defined_tasks(entry: Path, prefix: str = "") -> tuple[set[str], list[tuple[str, Path, str]]]:
    """Every task of the Taskfile `entry` and of its includes, by full name, and every `task:` call with its namespace."""
    content = yaml.safe_load(entry.read_text(encoding="utf-8")) or {}
    names: set[str] = set()
    calls: list[tuple[str, Path, str]] = []
    for task_name, task in (content.get("tasks") or {}).items():
        names.add(f"{prefix}{task_name}")
        body = task if isinstance(task, dict) else {"cmds": task}
        # A command calls a task through `task:`; a dependency is a task name, or `task:` too.
        steps = [step for step in body.get("cmds") or [] if isinstance(step, dict)]
        steps += [{"task": step} if isinstance(step, str) else step for step in body.get("deps") or []]
        calls.extend((prefix, entry, str(step["task"])) for step in steps if "task" in step)
    for namespace, included in _included(entry, content):
        if not included.is_file():
            calls.append((prefix, entry, f"<include {namespace}: {included.name} is missing>"))
            continue
        more_names, more_calls = defined_tasks(included, f"{prefix}{namespace}:")
        names |= more_names
        calls.extend(more_calls)
    return names, calls


def unresolved_task_calls(root: Path) -> list[str]:
    names, calls = defined_tasks(root / "Taskfile.yml")
    problems = []
    for prefix, path, target in calls:
        full = target[1:] if target.startswith(":") else f"{prefix}{target}"
        if full not in names:
            problems.append(f"{path.relative_to(root.resolve())} calls the task {target}, which the render does not define")
    return sorted(problems)


@pytest.mark.parametrize("name", [*sorted(LITE), *sorted(STANDARD)])
def test_the_task_files_call_only_scripts_of_the_render(name: str) -> None:
    root = _root(name)
    problems = missing_scripts(root, _task_files(root))
    assert problems == [], "\n".join(problems)


@pytest.mark.parametrize("name", [*sorted(LITE), *sorted(STANDARD)])
def test_the_task_files_call_only_tasks_of_the_render(name: str) -> None:
    root = _root(name).resolve()
    problems = unresolved_task_calls(root)
    assert problems == [], "\n".join(problems)


def test_a_script_call_is_read_behind_an_if_and_after_a_separator() -> None:
    assert script_calls("bash local/scripts/steps.sh run flux -- bash local/scripts/flux.sh up") == [
        "local/scripts/steps.sh",
        "local/scripts/flux.sh",
    ]
    assert script_calls('[ "$(bash local/scripts/preflight.sh profile)" = standard ]') == ["local/scripts/preflight.sh"]
    assert script_calls("echo bash is not a script") == []


def test_a_missing_script_and_a_missing_task_are_seen(tmp_path: Path) -> None:
    (tmp_path / "local" / "tasks").mkdir(parents=True)
    (tmp_path / "Taskfile.yml").write_text(
        "version: '3'\nincludes:\n  local:\n    taskfile: ./local/tasks/local.yml\ntasks:\n"
        "  up:\n    cmds:\n      - task: local:up\n      - task: local:gone\n",
        encoding="utf-8",
    )
    (tmp_path / "local" / "tasks" / "local.yml").write_text(
        "version: '3'\ntasks:\n  up:\n    cmds:\n      - cmd: bash local/scripts/absent.sh\n        if: 'true'\n",
        encoding="utf-8",
    )
    assert missing_scripts(tmp_path, _task_files(tmp_path)) == [
        "local/tasks/local.yml calls local/scripts/absent.sh, absent from the render"
    ]
    assert unresolved_task_calls(tmp_path.resolve()) == [
        "Taskfile.yml calls the task local:gone, which the render does not define"
    ]


# (d): the CI of a lite project asks for no job of the standard profile.


def _workflows(root: Path) -> dict[str, dict[str, Any]]:
    return {
        path.name: yaml.safe_load(path.read_text(encoding="utf-8"))
        for path in sorted((root / WORKFLOWS).glob("*.yml"))
    }


def _job_names(root: Path) -> set[str]:
    """The id and the name of every job: the ruleset names a job by its name, a reader by its id."""
    names: set[str] = set()
    for workflow in _workflows(root).values():
        for job_id, job in (workflow.get("jobs") or {}).items():
            names |= {str(job_id), str(job.get("name", job_id))}
    return names


def _envs(value: Any) -> Iterator[dict[str, Any]]:
    if isinstance(value, dict):
        env = value.get("env")
        if isinstance(env, dict):
            yield env
        for item in value.values():
            yield from _envs(item)
    elif isinstance(value, list):
        for item in value:
            yield from _envs(item)


def _required(root: Path) -> set[str]:
    ruleset = json.loads((root / RULESET).read_text(encoding="utf-8"))
    return {
        str(check["context"])
        for rule in ruleset.get("rules", [])
        for check in (rule.get("parameters") or {}).get("required_status_checks", [])
    }


@pytest.mark.parametrize("name", sorted(LITE))
def test_the_workflows_of_a_lite_render_run_no_job_of_the_standard_profile(name: str) -> None:
    root = _root(name)
    assert not _job_names(root) & STANDARD_JOBS, f"{name}: {sorted(_job_names(root) & STANDARD_JOBS)}"
    standard = sorted(
        f"{file}: {key}={env[key]}"
        for file, workflow in _workflows(root).items()
        for env in _envs(workflow)
        for key in PROFILE_KEYS & set(env)
        if str(env[key]) == "standard"
    )
    assert standard == [], f"{name}: a job of a lite project sets the standard profile: {standard}"


@pytest.mark.parametrize("name", sorted(LITE))
def test_the_ruleset_of_a_lite_render_requires_no_job_of_the_standard_profile(name: str) -> None:
    root = _root(name)
    assert not _required(root) & STANDARD_JOBS, f"{name}: {sorted(_required(root) & STANDARD_JOBS)}"
    assert "e2e-lite" in _required(root)


@pytest.mark.parametrize("name", sorted(STANDARD))
def test_a_standard_render_keeps_the_jobs_of_the_standard_profile(name: str) -> None:
    root = _root(name)
    assert STANDARD_JOBS <= _job_names(root)
    assert {"e2e-lite", "e2e-standard", "scan-images"} <= _required(root)
