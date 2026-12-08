"""No Taskfile of the blueprint keeps a fingerprint in `.task/` (spec 004, S37-8).

`celian check` leaves `.task/` out of the zone it compares
(apps/cli/src/celian/project_tree.py, CHECK_OUTPUTS): Task may write there while a
check runs. Task "stores its file fingerprints in `.task/` under the project
directory" and skips the commands of a task whose sources did not change. The
keys behind that are `sources` and `generates`, `status`, commands that say
whether work is needed, and `method` (`checksum`, `timestamp` or `none`), on a
task or "at the root of the Taskfile"; `TASK_TEMP_DIR` moves the folder
(<https://taskfile.dev/docs/guide/up-to-date>, Task 3.55.0, read on
2026-12-07).

No Taskfile of the blueprint holds one of these keys, so Task reads no
fingerprint there, and a file dropped in `.task/` changes no check. This test
keeps it so. The day a task needs one, `celian check` must empty `.task/`
before each run, or the zone must take the folder in, before this test
changes.

Part 2 runs the rule on small Taskfiles, so that a rule that stops failing is
noticed.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from inventory_support import REPO_ROOT

BLUEPRINT = REPO_ROOT / "blueprints" / "saas-b2b"
# A YAML key at the start of a line, after its indent and an optional "- ".
UP_TO_DATE_KEY = re.compile(r"^[ \t]*(?:-[ \t]+)?(sources|generates|status|method)[ \t]*:", re.M)
TASKFILE_VERSION = re.compile(r"^version:[ \t]*['\"]?3", re.M)
TASKS_KEY = re.compile(r"^tasks:", re.M)
# A Jinja tag of the blueprint, removed before the keys are read: the root
# Taskfile writes `{% endif %}version: '3'` on one line.
JINJA_TAG = re.compile(r"\{%.*?%\}")
SUFFIXES = (".yml", ".yaml", ".yml.jinja", ".yaml.jinja")
# The four Taskfiles of the blueprint today: the root one and its includes.
KNOWN = (
    "Taskfile.yml.jinja",
    "{% if 'gcp' in targets %}gcp{% endif %}/tasks/gcp.yml",
    "{% if 'local' in targets %}local{% endif %}/tasks/local.yml",
    "{% if 'local' in targets %}local{% endif %}/tasks/profile.yml.jinja",
)


def _text(path: Path) -> str:
    """The text of a file, its Jinja tags removed, each line kept in place."""
    return JINJA_TAG.sub("", path.read_text(encoding="utf-8"))


def taskfiles(root: Path) -> list[Path]:
    """Every file under root that is a Taskfile: version 3 and a tasks key."""
    found = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or not path.name.endswith(SUFFIXES):
            continue
        text = _text(path)
        if TASKFILE_VERSION.search(text) and TASKS_KEY.search(text):
            found.append(path)
    return found


def fingerprint_problems(root: Path) -> list[str]:
    """One line per key of an up-to-date check found in a Taskfile under root."""
    problems = []
    for path in taskfiles(root):
        text = _text(path)
        for match in UP_TO_DATE_KEY.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            relative = path.relative_to(root)
            problems.append(f"{relative}:{line}: {match[1]}: Task would keep a fingerprint in .task/")
    return problems


# Part 1: the real blueprint.


def test_the_four_taskfiles_of_the_blueprint_are_found() -> None:
    found = {str(path.relative_to(BLUEPRINT)) for path in taskfiles(BLUEPRINT)}

    assert set(KNOWN) <= found, sorted(found)


def test_no_taskfile_of_the_blueprint_has_an_up_to_date_check() -> None:
    problems = fingerprint_problems(BLUEPRINT)

    assert problems == [], "\n".join(problems)


# Part 2: the rule on small Taskfiles.


@pytest.mark.parametrize(
    "body",
    [
        "tasks:\n  build:\n    sources: ['src/**']\n    cmds: [make]\n",
        "tasks:\n  build:\n    generates:\n      - out/app\n    cmds: [make]\n",
        "tasks:\n  up:\n    status:\n      - test -f .ready\n    cmds: [./up.sh]\n",
        "method: timestamp\ntasks:\n  up:\n    cmds: [./up.sh]\n",
        "tasks:\n  build:\n{% if true %}    sources: ['src/**']\n{% endif %}    cmds: [make]\n",
    ],
)
def test_the_rule_finds_each_key(body: str, tmp_path: Path) -> None:
    (tmp_path / "Taskfile.yml").write_text(f"version: '3'\n{body}", encoding="utf-8")

    assert len(fingerprint_problems(tmp_path)) == 1


def test_the_rule_ignores_a_word_inside_a_command(tmp_path: Path) -> None:
    body = "tasks:\n  show:\n    cmds:\n      - echo status: fine\n      - kubectl get pod -o jsonpath='{.status}'\n"
    (tmp_path / "Taskfile.yml").write_text(f"version: '3'\n{body}", encoding="utf-8")

    assert fingerprint_problems(tmp_path) == []
