"""The CI of a render installs every tool that its hooks need before it runs them (spec 004, T002; RS-09; E25-5; acceptance criterion of the MVP, a CI that passes).

The job pre-commit of .github/workflows/ci.yml of a generated project runs
`pre-commit run --all-files` at the first push. pre-commit gives no
environment to a hook of language `unsupported` or `unsupported_script`
(`system` and `script` before pre-commit 4.4.0, still accepted as aliases):
such a hook runs what the PATH holds, and the runner holds no tool of the
project. Every other language of the hooks of a render gets its environment
from pre-commit itself: python, node (the node of the runner, or a copy that
pre-commit downloads) and golang (bootstrapped when go is missing); pygrep
needs nothing. Sources: https://pre-commit.com/ (sections "unsupported",
"node" and "golang"), and pre_commit/clientlib.py, pre_commit/all_languages.py,
pre_commit/languages/node.py and golang.py of pre-commit 4.7.0, the
PRE_COMMIT_VERSION of the workflow, all read on 2026-12-05.

On each of the five combinations, rendered by the CLI:
- every hook of the render is accounted for: a hook of `repo: local` whose
  language gets no environment is in HOOK_TOOLS, which names the tools it
  needs, and each tool that its script looks for with `command -v` is among
  them or among the commands of the runner; a hook of another repository
  comes from a repository of REMOTE_LANGUAGES, whose language pre-commit
  provides;
- the job of ci.yml that runs `pre-commit run` installs each of these tools
  in a step before the first `pre-commit run`, by
  `bash tests/tools/install.sh <dir> <tool>...`, and that step puts <dir> on
  $GITHUB_PATH; the installer of the render offers the tool;
- no step before the first `pre-commit run` is an action other than
  checkout, setup-uv and cache: no action installs a tool behind the back of
  install.sh, which checks each sum.

The job matrix-ci (<combination>) of .github/workflows/blueprint-matrix.yml
then replays that job on the render, with its tools only
(tests/ci/matrix-workflow-test.sh keeps the copy equal to ci.yml).
"""

from __future__ import annotations

import importlib.util
import re
import shlex
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

BLUEPRINT_TESTS = Path(__file__).resolve().parents[1] / "blueprint"
if str(BLUEPRINT_TESTS) not in sys.path:
    sys.path.insert(0, str(BLUEPRINT_TESTS))

from render import EXAMPLES, rendered  # noqa: E402  (the helper of tests/blueprint)


def _blueprint_fixture():
    """The `isolated_environment` fixture of tests/blueprint/conftest.py, reused as it is."""
    path = BLUEPRINT_TESTS / "conftest.py"
    loaded = importlib.util.spec_from_file_location("blueprint_conftest_ci", path)
    assert loaded is not None and loaded.loader is not None
    module = importlib.util.module_from_spec(loaded)
    loaded.loader.exec_module(module)
    return module.isolated_environment


isolated_environment = _blueprint_fixture()
pytestmark = pytest.mark.usefixtures("isolated_environment")

COMBINATIONS = {
    "local-lite": "local-lite.yaml",
    "local-standard": "local-standard.yaml",
    "both-lite": "both-lite.yaml",
    "both-standard": "golden.yaml",
    "gcp-only": "gcp-only.yaml",
}
ALL = sorted(COMBINATIONS)

WORKFLOW = ".github/workflows/ci.yml"
PRE_COMMIT_CONFIG = ".pre-commit-config.yaml"
INSTALLER = "tests/tools/install.sh"
# The languages that get no environment from pre-commit 4.7.0, with the aliases
# that it still accepts (clientlib.py maps system and script to them).
NO_ENVIRONMENT = frozenset({"unsupported", "unsupported_script", "system", "script"})
# The languages that pre-commit provides by itself, or that need nothing.
PROVIDED = frozenset({"python", "node", "golang", "pygrep"})
# The tools that each hook without an environment needs. A new hook of that
# kind fails the test until it is written here, and installed by ci.yml.
HOOK_TOOLS = {"betterleaks": ("betterleaks",)}
# Commands of the runner (ubuntu-latest) that a hook script may look for.
RUNNER_COMMANDS = frozenset({"bash", "sh", "git"})
SHELLS = frozenset({"bash", "sh"})
# The language of the hooks of each repository of the render, read in its
# .pre-commit-hooks.yaml at the rev of the render (cache of pre-commit on the
# workstation, 2026-12-05): pre-commit-hooks 3e8a870 (v6.0.0), markdownlint-cli2
# d4df4ce (v0.24.2), actionlint 914e7df (v1.7.12), shellcheck-py 745efac
# (v0.11.0.1), renovatebot/pre-commit-hooks 7197a54 (44.247.1),
# commitlint-pre-commit-hook 1f1ac45 (v9.27.0). A new repository fails the
# test until its manifest is read and its language written here.
REMOTE_LANGUAGES = {
    "https://github.com/pre-commit/pre-commit-hooks": "python",
    "https://github.com/DavidAnson/markdownlint-cli2": "node",
    "https://github.com/rhysd/actionlint": "golang",
    "https://github.com/shellcheck-py/shellcheck-py": "python",
    "https://github.com/renovatebot/pre-commit-hooks": "node",
    "https://github.com/alessandrojcm/commitlint-pre-commit-hook": "node",
}
# The actions that a step may use before the hooks run: none installs a tool
# that a hook needs.
KNOWN_ACTIONS = ("actions/checkout@", "astral-sh/setup-uv@", "actions/cache@")

PRE_COMMIT_RUN = re.compile(r"\bpre-commit\S*\s+run(?:\s|$)")
INSTALL = re.compile(r"^\s*bash\s+tests/tools/install\.sh\s+(?P<rest>.+?)\s*$", re.MULTILINE)
PATH_ADD = re.compile(r"^\s*echo\s+(?P<dir>\S+)\s*>>\s*\"?\$GITHUB_PATH\"?\s*$", re.MULTILINE)
COMMAND_CHECK = re.compile(r"\bcommand\s+-v\s+(?P<name>[A-Za-z0-9_.-]+)")
INSTALLER_CASE = re.compile(r'case "\$name" in\s*\n\s*(?P<names>[a-z0-9_ |-]+)\)\s*;;')


def _project(name: str) -> Path:
    return rendered(EXAMPLES / COMBINATIONS[name])


def _yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _hooks(project: Path) -> list[tuple[str, dict[str, Any]]]:
    """Each hook of the render with the URL of its repository."""
    config = _yaml(project / PRE_COMMIT_CONFIG)
    return [(repo["repo"], hook) for repo in config["repos"] for hook in repo["hooks"]]


def _looked_for(project: Path, entry: str) -> set[str]:
    """The commands that a hook entry needs: its own, or those its shell script looks for."""
    words = shlex.split(entry)
    if words[0] not in SHELLS:
        return {words[0]}
    script = project / words[1]
    assert script.is_file(), f"the entry '{entry}' runs {words[1]}, which the render lacks"
    return set(COMMAND_CHECK.findall(script.read_text(encoding="utf-8")))


def _needed(project: Path) -> dict[str, str]:
    """Each tool that a hook without an environment needs, with the hook."""
    needed: dict[str, str] = {}
    for repo, hook in _hooks(project):
        if repo != "local" or hook.get("language") not in NO_ENVIRONMENT:
            continue
        for tool in HOOK_TOOLS.get(hook["id"], ()):
            needed.setdefault(tool, hook["id"])
    return needed


def _offered(project: Path) -> set[str]:
    """The tools that the installer of the render accepts by name."""
    match = INSTALLER_CASE.search((project / INSTALLER).read_text(encoding="utf-8"))
    assert match, f"{INSTALLER} of the render has no case list of the tools it installs"
    return {name.strip() for name in match.group("names").split("|")}


def _steps_before_the_hooks(project: Path) -> dict[str, list[dict[str, Any]]]:
    """For each job of ci.yml that runs `pre-commit run`, its steps before the first one."""
    jobs = _yaml(project / WORKFLOW)["jobs"]
    found: dict[str, list[dict[str, Any]]] = {}
    for job_id, job in jobs.items():
        steps = job.get("steps", [])
        for index, step in enumerate(steps):
            if PRE_COMMIT_RUN.search(str(step.get("run", ""))):
                found[job_id] = steps[:index]
                break
    return found


def _installed(steps: list[dict[str, Any]]) -> set[str]:
    """The tools that install.sh installs in these steps, into a folder put on $GITHUB_PATH."""
    tools: set[str] = set()
    for step in steps:
        text = str(step.get("run", ""))
        on_path = {match.group("dir").strip("\"'") for match in PATH_ADD.finditer(text)}
        for match in INSTALL.finditer(text):
            words = shlex.split(match.group("rest"))
            if words and words[0] in on_path:
                tools.update(words[1:])
    return tools


@pytest.mark.parametrize("name", ALL)
def test_every_hook_of_the_render_gets_what_it_needs(name: str) -> None:
    project = _project(name)
    problems: list[str] = []
    for repo, hook in _hooks(project):
        language = hook.get("language")
        if repo != "local":
            known = REMOTE_LANGUAGES.get(repo)
            if known is None:
                problems.append(f"{repo} (hook {hook['id']}) is not in REMOTE_LANGUAGES: read its manifest")
            elif (language or known) not in PROVIDED:
                problems.append(f"hook {hook['id']} of {repo} has language {language or known}, which pre-commit does not provide")
            continue
        if language in PROVIDED:
            continue
        if language not in NO_ENVIRONMENT:
            problems.append(f"local hook {hook['id']} has language {language}, which this test does not know")
            continue
        declared = HOOK_TOOLS.get(hook["id"])
        if declared is None:
            problems.append(f"local hook {hook['id']} gets no environment and is not in HOOK_TOOLS")
            continue
        looked_for = _looked_for(project, hook["entry"])
        for tool in sorted(looked_for - set(declared) - RUNNER_COMMANDS):
            problems.append(f"local hook {hook['id']} needs {tool}, which HOOK_TOOLS does not name")
        for tool in sorted(set(declared) - looked_for):
            problems.append(f"HOOK_TOOLS names {tool} for {hook['id']}, whose entry never looks for it")
    assert not problems, f"{name}: " + "; ".join(problems)


@pytest.mark.parametrize("name", ALL)
def test_the_ci_installs_every_tool_of_the_hooks_before_running_them(name: str) -> None:
    project = _project(name)
    needed = _needed(project)
    assert needed, f"{name}: no hook without an environment found, the test reads nothing"
    jobs = _steps_before_the_hooks(project)
    assert jobs, f"{name}: no job of {WORKFLOW} runs pre-commit run"
    offered = _offered(project)
    problems: list[str] = []
    for job_id, steps in jobs.items():
        installed = _installed(steps)
        for tool, hook in sorted(needed.items()):
            if tool not in installed:
                problems.append(
                    f"job {job_id} runs pre-commit without installing {tool}, which hook {hook} needs:"
                    f' expected a step "bash {INSTALLER} <dir> {tool}" with <dir> put on $GITHUB_PATH'
                )
            if tool not in offered:
                problems.append(f"{INSTALLER} of the render does not offer {tool}")
    assert not problems, f"{name}, {WORKFLOW}: " + "; ".join(problems)


@pytest.mark.parametrize("name", ALL)
def test_no_action_installs_a_tool_before_the_hooks(name: str) -> None:
    project = _project(name)
    problems = [
        f"job {job_id} uses {step['uses']} before the hooks run"
        for job_id, steps in _steps_before_the_hooks(project).items()
        for step in steps
        if "uses" in step and not str(step["uses"]).startswith(KNOWN_ACTIONS)
    ]
    assert not problems, f"{name}, {WORKFLOW}: " + "; ".join(problems)
