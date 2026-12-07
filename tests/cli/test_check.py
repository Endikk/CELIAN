"""`celian check`: the checks of a generated project and the loop of corrections (spec 004, T012; FR-009 to FR-012; D32; RS-07).

The project is made by hand (check_testing.py) and the tools are fakes: no
real `task` or `pre-commit` runs. Codes: 0 every check passes, 1 only a file
of the agent fails, 2 the environment, 3 a person must act (`outside_zone`,
`blueprint`, `limit`).
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import signal
import time
from pathlib import Path
from typing import Any

import pytest
from celian import cli, project_check, project_tree, toolrun
from check_testing import (
    Bench,
    bench,  # noqa: F401 (fixture)
    git,
    hooks_body,
    plant_common_dir,
    task_body,
    without_local,
)

REPORT_KEYS = {"attempt", "status", "reason", "checks"}
CHECK_KEYS = {"name", "status", "duration_s", "output_tail", "files", "executable", "log", "wrong_tools", "install"}
STATUSES = {"pass", "fix", "env", "human"}
CHECK_STATUSES = {"pass", "fail", "skipped", "missing", "timeout", "error"}
# adr-check first, before any tool (decision of the DSI of 2026-12-05, E33-16).
FULL_ORDER = ["adr-check", "hooks", "static", "test", "up"]
# The real command, kept before the bench replaces it (check_testing.bench).
REAL_ADR_CHECK = project_check.adr_check_code
TREE = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
CREDENTIAL = "hunter2"


def _check(project: Path) -> project_check.Outcome:
    return project_check.check_project(project)


def _names(outcome: project_check.Outcome) -> list[str]:
    return [one["name"] for one in outcome.report["checks"]]


def _status_of(outcome: project_check.Outcome, name: str) -> str:
    return next(one["status"] for one in outcome.report["checks"] if one["name"] == name)


def _entries(bench: Bench) -> list[tuple[str, ...]]:
    return [call.argv for call in bench.tool_calls()]


def _adr_check(monkeypatch: pytest.MonkeyPatch, code: int, line: str = "") -> list[list[str]]:
    """Stand in for `celian adr-check`: answer `code` and print `line`."""
    seen: list[list[str]] = []

    def fake(root: Path) -> tuple[int, str]:
        seen.append(["adr-check", str(root)])
        return code, f"{line}\n" if line else ""

    monkeypatch.setattr(project_check, "adr_check_code", fake)
    return seen


# The tree of the render ---------------------------------------------------


@pytest.mark.usefixtures("isolated_environment")
def test_generate_records_the_tree_of_the_render(tmp_path: Path) -> None:
    from celian import generate as generate_module
    from generate_testing import make_blueprint, request

    blueprint = make_blueprint(tmp_path / "work")
    out = tmp_path / "out"

    assert generate_module.generate(request(blueprint, out)) == 0

    recorded = (out / ".git" / "celian" / "base-tree").read_text(encoding="utf-8").strip()
    assert TREE.match(recorded)
    listed = set(git(out, tmp_path, "ls-tree", "-r", "--name-only", recorded).splitlines())
    rendered = {
        str(path.relative_to(out))
        for path in out.rglob("*")
        if path.is_file() and ".git" not in path.relative_to(out).parts
    }
    assert listed == rendered
    assert git(out, tmp_path, "rev-list", "--all", "--count") == "0"


def test_the_recorded_tree_is_the_tree_of_every_file(bench: Bench) -> None:
    recorded = (bench.state() / "base-tree").read_text(encoding="utf-8").strip()

    listed = git(bench.project, bench.home, "ls-tree", "-r", "--name-only", recorded).splitlines()

    assert "celian.spec.yaml" in listed
    assert "docs/adr/0001-database.md" in listed
    assert "local/README.md" in listed


# Code 0 -------------------------------------------------------------------


def test_a_clean_render_passes_every_check_in_order_with_code_0(bench: Bench) -> None:
    outcome = _check(bench.project)

    assert outcome.code == 0
    assert outcome.report["status"] == "pass"
    assert outcome.report["reason"] is None
    assert outcome.report["attempt"] == 0
    assert _names(outcome) == FULL_ORDER
    assert _entries(bench) == [
        ("run", "--all-files", "--show-diff-on-failure"),
        ("-x", "check"),
        ("-x", "test"),
        ("-x", "up"),
    ]


def test_check_runs_the_adr_check_of_the_cli(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The hand-made spec of the bench lacks the targets: the real `adr-check`
    # refuses it with code 1, and the spec is in the zone of the agent.
    monkeypatch.setattr(project_check, "adr_check_code", REAL_ADR_CHECK)

    outcome = _check(bench.project)

    assert "adr-check" in cli.COMMANDS
    assert (outcome.code, outcome.report["status"]) == (1, "fix")
    adr = next(one for one in outcome.report["checks"] if one["name"] == "adr-check")
    assert adr["status"] == "fail"
    assert "error" in adr["output_tail"]
    assert (bench.project / adr["log"]).read_text(encoding="utf-8").strip()
    assert bench.calls("task") == []


def test_without_local_the_start_is_not_run(bench: Bench) -> None:
    other = without_local(bench)

    outcome = _check(other.project)

    assert outcome.code == 0
    assert "up" not in _names(outcome)
    assert ("-x", "up") not in _entries(other)


def test_the_hooks_see_every_file_of_the_render_in_the_index(bench: Bench) -> None:
    _check(bench.project)

    hooks = [call for call in bench.calls("pre-commit") if "--all-files" in call.argv]
    assert len(hooks) == 1
    assert {"README.md", "celian.spec.yaml", "local/README.md", "src/app.txt"} <= set(
        hooks[0].index
    )


def test_last_check_records_the_tree_and_the_result(bench: Bench) -> None:
    outcome = _check(bench.project)

    last = json.loads((bench.state() / "last-check.json").read_text(encoding="utf-8"))
    assert last["status"] == "pass"
    assert TREE.match(last["tree"])
    assert {key: last[key] for key in REPORT_KEYS} == json.loads(json.dumps(outcome.report))
    assert (bench.state() / "attempts").read_text(encoding="utf-8").strip() == "1"


def test_the_output_of_the_task_cache_is_not_a_change(bench: Bench) -> None:
    bench.write(".task/checksum/check", "0\n")

    assert _check(bench.project).code == 0


# The zone of the agent ----------------------------------------------------


@pytest.mark.parametrize(
    ("action", "path"),
    [
        ("modify", "README.md"),
        ("modify", ".gitignore"),
        ("modify", "Taskfile.yml"),
        ("add", "src/extra.txt"),
        ("add", ".env"),
        ("add", "docs/adr/drafts/0002-cache.md"),
        ("add", "docs/adr/0002-cache.txt"),
        ("delete", "src/app.txt"),
        ("delete", "docs/adr/0001-database.md"),
    ],
)
def test_a_change_outside_the_zone_is_code_3_and_runs_nothing(
    bench: Bench, action: str, path: str
) -> None:
    target = bench.project / path
    if action == "delete":
        target.unlink()
    else:
        bench.write(path, "changed by the agent\n")

    outcome = _check(bench.project)

    assert outcome.code == 3
    assert outcome.report["status"] == "human"
    assert outcome.report["reason"] == "outside_zone"
    assert outcome.report["checks"][0]["name"] == "zone"
    assert outcome.report["checks"][0]["files"] == [path]
    assert bench.tool_calls() == []


def test_new_and_changed_adr_and_the_spec_are_in_the_zone(bench: Bench) -> None:
    bench.write("docs/adr/0002-cache.md", "# ADR 0002\n")
    bench.write("docs/adr/0001-database.md", "# ADR 0001\n\nContext written by the agent.\n")
    bench.write("celian.spec.yaml", "schema_version: 1\nname: agreed-change\n")

    outcome = _check(bench.project)

    assert outcome.code == 0
    agent = [call.argv for call in bench.calls("pre-commit") if "--files" in call.argv]
    assert agent == [
        (
            "run",
            "--show-diff-on-failure",
            "--files",
            "docs/adr/0001-database.md",
            "docs/adr/0002-cache.md",
        )
    ]
    assert _names(outcome)[:2] == ["adr-check", "hooks-agent"]


def test_a_file_the_hooks_rewrite_is_blamed_on_the_blueprint_on_the_next_pass(
    bench: Bench,
) -> None:
    bench.fake("pre-commit", hooks_body(fail_all=True, touch="README.md"))

    first = _check(bench.project)
    second = _check(bench.project)

    assert (first.code, first.report["reason"]) == (3, "blueprint")
    hooks = next(one for one in first.report["checks"] if one["name"] == "hooks")
    assert hooks["files"] == ["README.md"]
    assert (second.code, second.report["reason"]) == (3, "blueprint")
    assert second.report["checks"][0]["files"] == ["README.md"]
    assert len(bench.calls("pre-commit")) == 1


def test_a_check_that_leaves_an_ignored_file_is_blamed_on_the_blueprint(bench: Bench) -> None:
    bench.fake("task", task_body(output='if [ "$2" = test ]; then : > .env.cache; fi'))

    first = _check(bench.project)
    second = _check(bench.project)

    assert (first.code, first.report["reason"]) == (3, "blueprint")
    assert next(one for one in first.report["checks"] if one["name"] == "test")["files"] == [
        ".env.cache"
    ]
    assert (second.code, second.report["reason"]) == (3, "blueprint")


# The noise of the system (decision of the DSI of 2026-12-05, E33-17) -----------


@pytest.mark.parametrize(
    "path",
    [
        ".DS_Store",
        "docs/adr/.DS_Store",
        "src/deep/folder/.DS_Store",
        "Thumbs.db",
        "docs/adr/Thumbs.db",
        "src/deep/folder/Thumbs.db",
    ],
)
def test_the_noise_of_the_system_is_no_change_and_stays_out_of_the_index(
    bench: Bench, path: str
) -> None:
    bench.write(path, "written by the file manager\n")

    outcome = _check(bench.project)

    assert outcome.code == 0, outcome.report
    assert path not in git(bench.project, bench.home, "ls-files").splitlines()


@pytest.mark.parametrize(
    "path", ["DS_Store", "src/.DS_Store.txt", "Thumbs.db.bak", "src/Thumbs.db/notes.txt"]
)
def test_a_file_that_only_looks_like_noise_still_counts(bench: Bench, path: str) -> None:
    bench.write(path, "changed by the agent\n")

    outcome = _check(bench.project)

    assert (outcome.code, outcome.report["reason"]) == (3, "outside_zone")
    assert outcome.report["checks"][0]["files"] == [path]


def test_noise_left_by_a_check_is_not_blamed_on_the_blueprint(bench: Bench) -> None:
    bench.fake(
        "task",
        task_body(output='if [ "$2" = test ]; then : > src/Thumbs.db; : > .DS_Store; fi'),
    )

    first = _check(bench.project)
    second = _check(bench.project)

    assert (first.code, second.code) == (0, 0), (first.report, second.report)


# The repository itself (verdict of [SECU], point 2c) -----------------------


def _append_config(bench: Bench, text: str) -> None:
    with (bench.project / ".git" / "config").open("a", encoding="utf-8") as handle:
        handle.write(text)


def test_a_hooks_path_in_the_git_config_is_code_3_before_any_run(bench: Bench) -> None:
    _append_config(bench, "[core]\n\thooksPath = /dev/null\n")

    outcome = _check(bench.project)

    assert (outcome.code, outcome.report["reason"]) == (3, "outside_zone")
    assert outcome.report["checks"][0]["name"] == "repository"
    assert "core.hookspath" in outcome.report["checks"][0]["output_tail"]
    assert bench.tool_calls() == []


def test_an_fsmonitor_is_refused_before_git_reads_the_index(bench: Bench) -> None:
    marker = bench.root / "fsmonitor-ran"
    trap = bench.root / "fsmonitor.sh"
    trap.write_text(f"#!/bin/sh\n: > '{marker}'\nexit 1\n", encoding="utf-8")
    trap.chmod(0o755)
    _append_config(bench, f"[core]\n\tfsmonitor = {trap}\n")

    outcome = _check(bench.project)

    assert (outcome.code, outcome.report["reason"]) == (3, "outside_zone")
    assert not marker.exists()
    assert bench.tool_calls() == []
    assert all(call.argv[0] in {"config", "rev-parse"} for call in bench.calls("git"))


@pytest.mark.parametrize(
    "path", [".git/hooks/post-checkout", ".git/info/attributes", ".git/hooks/pre-push"]
)
def test_a_hook_or_an_attribute_file_in_git_is_code_3(bench: Bench, path: str) -> None:
    bench.write(path, "#!/bin/sh\nexit 0\n")

    outcome = _check(bench.project)

    assert (outcome.code, outcome.report["reason"]) == (3, "outside_zone")
    assert outcome.report["checks"][0]["files"] == [path]
    assert bench.tool_calls() == []


@pytest.mark.parametrize("as_link", [False, True], ids=["file", "link"])
def test_a_common_dir_named_in_git_is_code_3_and_its_hooks_never_run(
    bench: Bench, as_link: bool
) -> None:
    marker = plant_common_dir(bench, as_link=as_link)

    outcome = _check(bench.project)

    assert (outcome.code, outcome.report["reason"]) == (3, "outside_zone")
    assert outcome.report["checks"][0]["files"] == [".git/commondir"]
    assert not marker.exists()
    assert bench.tool_calls() == []


def test_the_hooks_of_pre_commit_and_the_samples_are_allowed(bench: Bench) -> None:
    bench.write(".git/hooks/pre-commit", "#!/bin/sh\n")
    bench.write(".git/hooks/commit-msg", "#!/bin/sh\n")

    assert _check(bench.project).code == 0


def test_the_keys_git_init_writes_are_all_allowed(tmp_path: Path) -> None:
    project = tmp_path / "fresh"
    project.mkdir()
    git(project, tmp_path, "init", "-q", "-b", "main")

    assert project_tree.repository_problems(project) == []


def test_a_remote_and_its_branch_are_allowed(bench: Bench) -> None:
    _append_config(
        bench,
        '[remote "origin"]\n\turl = https://example.invalid/team/project.git\n'
        "\tfetch = +refs/heads/*:refs/remotes/origin/*\n"
        '[branch "main"]\n\tremote = origin\n\tmerge = refs/heads/main\n',
    )

    assert _check(bench.project).code == 0


def test_a_tool_planted_in_the_project_never_runs(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    marker = bench.root / "planted-ran"
    for name in ("git", "task", "pre-commit"):
        bench.write(name, f"#!/bin/sh\n: > '{marker}'\nexit 0\n")
        (bench.project / name).chmod(0o755)
    monkeypatch.setenv("PATH", os.pathsep.join(["", ".", str(bench.bin)]))
    monkeypatch.chdir(bench.project)

    outcome = _check(bench.project)

    assert (outcome.code, outcome.report["reason"]) == (3, "outside_zone")
    assert not marker.exists()


# Code 3, blueprint, and code 2, environment --------------------------------


@pytest.mark.parametrize(
    ("entry", "fake", "body"),
    [
        ("hooks", "pre-commit", hooks_body(fail_all=True)),
        ("static", "task", task_body("check")),
        ("test", "task", task_body("test")),
        ("up", "task", task_body("up")),
    ],
)
def test_a_failure_of_a_blueprint_check_is_code_3_and_stops_the_next_ones(
    bench: Bench, entry: str, fake: str, body: str
) -> None:
    bench.fake(fake, body)

    outcome = _check(bench.project)

    assert (outcome.code, outcome.report["reason"]) == (3, "blueprint")
    assert _status_of(outcome, entry) == "fail"
    after = FULL_ORDER[FULL_ORDER.index(entry) + 1 :]
    assert all(_status_of(outcome, name) == "skipped" for name in after)
    ran = {call.argv[-1] for call in bench.calls("task")}
    assert not ran & {"check" if name == "static" else name for name in after}


def test_a_refusal_of_the_preflight_of_up_is_code_2(bench: Bench) -> None:
    bench.fake("task", task_body("up", preflight=False))

    outcome = _check(bench.project)

    assert (outcome.code, outcome.report["status"]) == (2, "env")
    assert outcome.report["reason"] == "preflight"


def test_a_missing_tool_is_code_2_and_nothing_runs(bench: Bench) -> None:
    bench.remove_fake("task")

    outcome = _check(bench.project)

    assert (outcome.code, outcome.report["reason"]) == (2, "missing_tool")
    assert {one["status"] for one in outcome.report["checks"]} == {"missing"}
    assert bench.tool_calls() == []


def test_a_tool_that_resolves_inside_the_project_is_code_2(bench: Bench) -> None:
    bench.write(".task/task", "#!/bin/sh\nexit 0\n")
    (bench.project / ".task" / "task").chmod(0o755)
    bench.remove_fake("task")
    (bench.bin / "task").symlink_to(bench.project / ".task" / "task")

    outcome = _check(bench.project)

    assert (outcome.code, outcome.report["reason"]) == (2, "tool_in_project")
    assert bench.tool_calls() == []


def test_a_timeout_is_code_2_and_leaves_no_process(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    pids = bench.root / "pids"
    pids.mkdir()
    bench.fake(
        "task",
        "trap '' TERM\n"
        f"/bin/sleep 300 &\necho $! > '{pids}/grandchild'\necho $$ > '{pids}/child'\nwait\n",
    )
    # Long enough for the fake to set its trap and write both pids on a busy machine.
    monkeypatch.setitem(toolrun.TIMEOUTS_S, "static", 3)
    monkeypatch.setattr(toolrun, "KILL_GRACE_S", 1)

    outcome = _check(bench.project)

    assert (outcome.code, outcome.report["reason"]) == (2, "timeout")
    assert _status_of(outcome, "static") == "timeout"
    for name in ("child", "grandchild"):
        pid = int((pids / name).read_text(encoding="utf-8"))
        assert _gone(pid), f"{name} {pid} survived"


def _gone(pid: int) -> bool:
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.05)
    os.kill(pid, signal.SIGKILL)
    return False


def test_a_folder_without_the_recorded_tree_is_code_2(bench: Bench) -> None:
    (bench.state() / "base-tree").unlink()

    outcome = _check(bench.project)

    assert (outcome.code, outcome.report["reason"]) == (2, "not_a_project")
    assert bench.tool_calls() == []


def test_a_sub_folder_of_the_project_is_code_2(bench: Bench) -> None:
    outcome = _check(bench.project / "docs")

    assert (outcome.code, outcome.report["reason"]) == (2, "not_a_project")


def test_a_second_check_at_the_same_time_is_code_2(bench: Bench) -> None:
    lock = bench.state() / "lock"
    descriptor = os.open(lock, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        outcome = _check(bench.project)
    finally:
        os.close(descriptor)

    assert (outcome.code, outcome.report["reason"]) == (2, "busy")
    assert bench.tool_calls() == []


# Code 1, the files of the agent --------------------------------------------


def test_only_an_adr_failing_is_code_1(bench: Bench, monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _adr_check(monkeypatch, 1, "adr: /components/cache has no ADR")

    outcome = _check(bench.project)

    assert (outcome.code, outcome.report["status"]) == (1, "fix")
    assert outcome.report["reason"] is None
    assert _status_of(outcome, "adr-check") == "fail"
    adr = next(one for one in outcome.report["checks"] if one["name"] == "adr-check")
    assert "/components/cache has no ADR" in adr["output_tail"]
    assert seen == [["adr-check", str(bench.project.resolve())]]


def test_hooks_failing_on_the_files_of_the_agent_is_code_1(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    _adr_check(monkeypatch, 0)
    bench.write("docs/adr/0002-cache.md", "# ADR 0002 \n")
    bench.fake("pre-commit", hooks_body(fail_files=True))

    outcome = _check(bench.project)

    assert (outcome.code, outcome.report["status"]) == (1, "fix")
    agent = next(one for one in outcome.report["checks"] if one["name"] == "hooks-agent")
    assert (agent["status"], agent["files"]) == ("fail", ["docs/adr/0002-cache.md"])
    assert bench.calls("task") == []
    assert _status_of(outcome, "adr-check") == "pass"


def test_adr_check_runs_before_any_tool(bench: Bench, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[int] = []

    def fake(root: Path) -> tuple[int, str]:
        seen.append(len(bench.tool_calls()))
        return 0, ""

    monkeypatch.setattr(project_check, "adr_check_code", fake)
    bench.write("docs/adr/0002-cache.md", "# ADR 0002\n")

    outcome = _check(bench.project)

    assert outcome.code == 0
    assert seen == [0]
    assert _names(outcome) == ["adr-check", "hooks-agent", *FULL_ORDER[1:]]


def test_an_adr_failure_stops_before_the_checks_of_the_blueprint(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    _adr_check(monkeypatch, 1)
    bench.write("docs/adr/0002-cache.md", "# ADR 0002\n")
    bench.fake("task", task_body("test"))

    outcome = _check(bench.project)

    assert (outcome.code, outcome.report["status"]) == (1, "fix")
    assert _status_of(outcome, "hooks-agent") == "pass"
    assert all(_status_of(outcome, name) == "skipped" for name in FULL_ORDER[1:])
    assert bench.calls("task") == []
    assert not [call for call in bench.calls("pre-commit") if "--all-files" in call.argv]


def test_an_adr_check_that_cannot_run_is_code_2_and_runs_no_tool(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    _adr_check(monkeypatch, 2)

    outcome = _check(bench.project)

    assert (outcome.code, outcome.report["reason"]) == (2, "adr_check")
    assert bench.tool_calls() == []


# The limit (D32) -------------------------------------------------------------


def test_the_fourth_correction_is_code_3_limit(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    _adr_check(monkeypatch, 1)
    attempts = []
    for number in range(4):
        bench.write("docs/adr/0002-cache.md", f"# ADR 0002, version {number}\n")
        outcome = _check(bench.project)
        attempts.append((outcome.code, outcome.report["attempt"]))
    before = len(bench.tool_calls())
    bench.write("docs/adr/0002-cache.md", "# ADR 0002, version 4\n")

    limit = _check(bench.project)

    assert attempts == [(1, 0), (1, 1), (1, 2), (1, 3)]
    assert (limit.code, limit.report["status"], limit.report["reason"]) == (3, "human", "limit")
    assert limit.report["attempt"] == project_check.MAX_CORRECTIONS == 3
    assert len(bench.tool_calls()) == before


def test_a_new_pass_on_the_same_tree_keeps_its_number(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    _adr_check(monkeypatch, 1)

    first = _check(bench.project)
    again = _check(bench.project)
    bench.write("docs/adr/0002-cache.md", "# ADR 0002\n")
    corrected = _check(bench.project)

    assert [first.report["attempt"], again.report["attempt"], corrected.report["attempt"]] == [
        0,
        0,
        1,
    ]


def test_a_refusal_before_any_run_does_not_count_as_a_pass(bench: Bench) -> None:
    bench.remove_fake("task")

    _check(bench.project)

    assert not (bench.state() / "attempts").exists()


# The report ------------------------------------------------------------------


def _assert_report_shape(report: dict[str, Any]) -> None:
    assert set(report) == REPORT_KEYS
    assert report["status"] in STATUSES
    assert isinstance(report["attempt"], int) and 0 <= report["attempt"] <= 3
    for one in report["checks"]:
        assert set(one) == CHECK_KEYS
        assert one["status"] in CHECK_STATUSES
        assert isinstance(one["duration_s"], float)
        assert isinstance(one["output_tail"], str)
        assert isinstance(one["files"], list)
        # S43-1: the tools named by a line `wrong tool:`, and the command of the CLI.
        assert isinstance(one["wrong_tools"], list)
        assert one["install"] is None or isinstance(one["install"], str)


def test_the_json_report_follows_the_data_model(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    code = cli.main(["check", str(bench.project), "--json"])

    report = json.loads(capsys.readouterr().out)
    assert code == 0
    _assert_report_shape(report)
    hooks = next(one for one in report["checks"] if one["name"] == "hooks")
    assert hooks["executable"] == str(bench.bin / "pre-commit")
    assert hooks["log"] == ".git/celian/logs/0-hooks.log"


def test_a_failed_report_keeps_its_shape(bench: Bench, capsys: pytest.CaptureFixture[str]) -> None:
    bench.write("README.md", "changed\n")

    code = cli.main(["check", str(bench.project), "--json"])

    assert code == 3
    _assert_report_shape(json.loads(capsys.readouterr().out))


def test_the_report_carries_no_value_of_the_environment(
    bench: Bench, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("HTTPS_PROXY", f"http://alice:{CREDENTIAL}@proxy.example.invalid:3128")

    cli.main(["check", str(bench.project), "--json"])

    assert CREDENTIAL not in capsys.readouterr().out


def test_the_text_output_shows_each_check_and_its_duration(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    code = cli.main(["check", str(bench.project)])

    lines = capsys.readouterr().out.splitlines()
    assert code == 0
    shown = [re.match(r"^check (?P<name>[a-z-]+): (?P<status>[a-z]+), \d+\.\d{3} s", line) for line in lines]
    assert [match.group("name") for match in shown if match] == FULL_ORDER
    assert lines[-1] == "result: pass, attempt 0 of 3"


def test_the_logs_are_private_to_the_owner(bench: Bench) -> None:
    _check(bench.project)

    logs = bench.state() / "logs"
    assert logs.stat().st_mode & 0o777 == 0o700
    assert bench.state().stat().st_mode & 0o777 == 0o700
    files = sorted(logs.iterdir())
    assert [path.name for path in files] == [
        "0-adr-check.log",
        "0-hooks.log",
        "0-static.log",
        "0-test.log",
        "0-up.log",
    ]
    assert all(path.stat().st_mode & 0o777 == 0o600 for path in files)


def test_check_is_a_command_of_the_cli() -> None:
    assert "check" in cli.COMMANDS
