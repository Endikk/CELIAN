"""`celian commit`: the first commit of a generated project (spec 004, T014; FR-014; RS-07, RS-08).

The project is made by hand and the tools are fakes (check_testing.py). The
fake `git` hands `commit` over to the real Git, so the hooks that a fake
`pre-commit install` writes into `.git/hooks/` really run. Codes: 0 the commit
is made; 2 the environment (a missing tool, a `core.hooksPath` of the machine,
a failed run, another run in progress); 3 a person must act (no passing check
for the current tree, a commit already there, `.git/` or the zone changed).
"""

from __future__ import annotations

import fcntl
import json
import os
import shutil
from pathlib import Path
from typing import Any

import pytest
import yaml
from celian import cli, project_check, toolrun
from check_testing import (
    Bench,
    bench,  # noqa: F401 (fixture)
    git,
    plant_common_dir,
    write_identity,
)

GOLDEN = Path(__file__).resolve().parents[2] / "golden" / "saas-b2b"
MESSAGE = "chore: generate the project from the CELIAN blueprint"
# Sockets of the agents that sign a commit (decision of the DSI of 2026-12-05,
# RS-07, point 5): the `commit` entry gets them, no other run does.
SIGNING = {
    "SSH_AUTH_SOCK": "/nonexistent/agent.sock",
    "GPG_AGENT_INFO": "/nonexistent/S.gpg-agent:0:1",
}
# The rules of @commitlint/config-conventional 21.2.4, the config that the
# commitlint hook of the render installs, read on 2026-12-07 in its source,
# https://raw.githubusercontent.com/conventional-changelog/commitlint/v21.2.4/@commitlint/config-conventional/src/index.ts,
# and in the copy that pre-commit installed for that hook. A new major version
# may change them: the test then asks for a new reading (E34-2).
CONVENTIONAL_TYPES = frozenset(
    {"build", "chore", "ci", "docs", "feat", "fix", "perf", "refactor", "revert", "style", "test"}
)
HEADER_MAX_LENGTH = 100
READ_CONFIG = "@commitlint/config-conventional@21."


def _commit(project: Path) -> Any:
    from celian.commit import commit_project

    return commit_project(project)


@pytest.fixture
def passed(bench: Bench) -> Bench:
    """A render whose last check passed on its current tree; the records start empty."""
    write_identity(bench.home)
    outcome = project_check.check_project(bench.project)
    assert outcome.code == 0, outcome.report
    shutil.rmtree(bench.records)
    bench.records.mkdir()
    return bench


def _runs(bench: Bench) -> list[tuple[str, tuple[str, ...]]]:
    """The runs of the table: pre-commit, and git when it commits."""
    return [
        (call.tool, call.argv)
        for call in bench.calls()
        if call.tool == "pre-commit" or (call.tool == "git" and call.argv[:1] == ("commit",))
    ]


def _commit_count(bench: Bench) -> int:
    return int(git(bench.project, bench.home, "rev-list", "--all", "--count"))


def _last_check(bench: Bench) -> Path:
    return bench.state() / "last-check.json"


def _install_hooks(bench: Bench, *, commit_msg_code: int = 0, extra: str = "") -> Path:
    """A fake `pre-commit install` that writes the two hooks; each notes that it ran."""
    marks = bench.root / "marks"
    marks.mkdir(exist_ok=True)
    sources = bench.root / "hook-sources"
    sources.mkdir(exist_ok=True)
    (sources / "pre-commit").write_text(
        f"#!/bin/sh\n/usr/bin/env > '{marks}/pre-commit'\nexit 0\n", encoding="utf-8"
    )
    (sources / "commit-msg").write_text(
        f"#!/bin/sh\n/bin/cat \"$1\" > '{marks}/commit-msg'\nexit {commit_msg_code}\n",
        encoding="utf-8",
    )
    bench.fake(
        "pre-commit",
        'if [ "$1" = install ]; then\n'
        f"  /bin/cp '{sources}/pre-commit' '{sources}/commit-msg' .git/hooks/\n"
        "  /bin/chmod 755 .git/hooks/pre-commit .git/hooks/commit-msg\n"
        f"{extra}"
        "fi\nexit 0",
    )
    return marks


# Code 0 -----------------------------------------------------------------------


def test_a_pass_for_the_current_tree_installs_the_hooks_then_commits(passed: Bench) -> None:
    outcome = _commit(passed.project)

    assert outcome.code == 0, outcome
    assert _runs(passed) == [
        ("pre-commit", ("install", "--overwrite")),
        ("git", ("commit", "-q", "-m", MESSAGE)),
    ]
    assert _commit_count(passed) == 1
    assert git(passed.project, passed.home, "log", "-1", "--format=%B") == MESSAGE
    last = json.loads(_last_check(passed).read_text(encoding="utf-8"))
    assert git(passed.project, passed.home, "rev-parse", "HEAD^{tree}") == last["tree"]


def test_the_hooks_of_the_project_run_during_the_commit(passed: Bench) -> None:
    marks = _install_hooks(passed)

    outcome = _commit(passed.project)

    assert outcome.code == 0, outcome
    assert (marks / "pre-commit").is_file()
    assert (marks / "commit-msg").read_text(encoding="utf-8").strip() == MESSAGE


def test_the_commit_never_bypasses_the_hooks(
    passed: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    marks = _install_hooks(passed)
    monkeypatch.setenv("SKIP", "betterleaks,commitlint")
    monkeypatch.setenv("PRE_COMMIT_ALLOW_NO_CONFIG", "1")

    outcome = _commit(passed.project)

    assert outcome.code == 0, outcome
    assert not {"--no-verify", "-n"} & set(toolrun.COMMANDS["commit"])
    for call in passed.calls():
        assert not {"--no-verify", "-n"} & set(call.argv), call
        assert "SKIP" not in call.env and "PRE_COMMIT_ALLOW_NO_CONFIG" not in call.env, call
    assert "SKIP=" not in (marks / "pre-commit").read_text(encoding="utf-8")


def test_the_agents_of_signature_reach_the_commit_alone(
    passed: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    for key, value in SIGNING.items():
        monkeypatch.setenv(key, value)

    outcome = _commit(passed.project)

    assert outcome.code == 0, outcome
    committing = [call for call in passed.calls("git") if call.argv[:1] == ("commit",)]
    others = [call for call in passed.calls() if call not in committing]
    assert len(committing) == 1
    assert {key: committing[0].env.get(key) for key in SIGNING} == SIGNING
    assert others and all(not set(SIGNING) & set(call.env) for call in others)


def test_without_agents_the_commit_gets_no_signing_variable(
    passed: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    for key in SIGNING:
        monkeypatch.delenv(key, raising=False)

    outcome = _commit(passed.project)

    assert outcome.code == 0, outcome
    assert all(not set(SIGNING) & set(call.env) for call in passed.calls())


def test_the_logs_of_the_commit_are_private(passed: Bench) -> None:
    _commit(passed.project)

    logs = passed.state() / "logs"
    for name in ("0-hooks-install.log", "0-commit.log"):
        assert (logs / name).stat().st_mode & 0o777 == 0o600


# The commit message and the commitlint hook of the render -----------------------


def test_the_message_meets_the_commitlint_rules_of_the_render() -> None:
    config = yaml.safe_load((GOLDEN / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
    hooks = [
        hook for repo in config["repos"] for hook in repo.get("hooks", ()) if hook["id"] == "commitlint"
    ]
    rc = yaml.safe_load((GOLDEN / ".commitlintrc.yaml").read_text(encoding="utf-8"))
    message = toolrun.COMMANDS["commit"][-1]
    header, *body = message.split("\n")
    kind, separator, subject = header.partition(": ")

    # `pre-commit install` without --hook-type installs these types.
    assert {"pre-commit", "commit-msg"} <= set(config["default_install_hook_types"])
    assert len(hooks) == 1 and hooks[0]["stages"] == ["commit-msg"]
    assert [dep[: len(READ_CONFIG)] for dep in hooks[0]["additional_dependencies"]] == [READ_CONFIG]
    assert rc == {"extends": ["@commitlint/config-conventional"]}
    assert message == MESSAGE and body == []
    assert separator and kind in CONVENTIONAL_TYPES and kind == kind.lower()
    assert len(header) <= HEADER_MAX_LENGTH and header == header.strip()
    assert subject and not subject.endswith(".")
    # subject-case: never sentence-, start-, pascal- or upper-case. All four put
    # an upper-case letter first (to-case.ts of @commitlint/ensure 21.2.4).
    assert subject[0].islower()


# Code 3, no pass for the current tree --------------------------------------------


def _spoil(bench: Bench, how: str) -> None:
    last = _last_check(bench)
    data = json.loads(last.read_text(encoding="utf-8"))
    if how == "absent":
        last.unlink()
    elif how in {"fix", "env", "human"}:
        last.write_text(json.dumps({**data, "status": how}), encoding="utf-8")
    elif how == "other tree":
        last.write_text(json.dumps({**data, "tree": "0" * 40}), encoding="utf-8")
    elif how == "no tree":
        last.write_text(json.dumps({k: v for k, v in data.items() if k != "tree"}), encoding="utf-8")
    elif how == "attempt not a number":
        last.write_text(json.dumps({**data, "attempt": "0"}), encoding="utf-8")
    elif how == "malformed":
        last.write_text("{", encoding="utf-8")
    elif how == "link":
        copy = bench.root / "copy.json"
        copy.write_text(json.dumps(data), encoding="utf-8")
        last.unlink()
        last.symlink_to(copy)
    elif how == "adr written since":
        bench.write("docs/adr/0002-cache.md", "# ADR 0002\n")


@pytest.mark.parametrize(
    "how",
    [
        "absent",
        "fix",
        "env",
        "human",
        "other tree",
        "no tree",
        "attempt not a number",
        "malformed",
        "link",
        "adr written since",
    ],
)
def test_without_a_pass_for_the_current_tree_it_is_code_3_and_runs_nothing(
    passed: Bench, how: str
) -> None:
    _spoil(passed, how)

    outcome = _commit(passed.project)

    assert outcome.code == 3, outcome
    assert _runs(passed) == []
    assert _commit_count(passed) == 0
    assert any(line.startswith("refused: ") for line in outcome.err)


def test_a_new_ignored_file_since_the_pass_is_code_3(passed: Bench) -> None:
    passed.write(".env", "LOCAL_SETTING=1\n")

    outcome = _commit(passed.project)

    assert outcome.code == 3, outcome
    assert any(".env" in line for line in outcome.err)
    assert _runs(passed) == []


def test_a_second_commit_is_code_3(passed: Bench) -> None:
    first = _commit(passed.project)
    before = len(_runs(passed))

    second = _commit(passed.project)

    assert (first.code, second.code) == (0, 3)
    assert len(_runs(passed)) == before
    assert _commit_count(passed) == 1


# Code 3, the repository itself (verdict of [SECU], point 2c) ---------------------


@pytest.mark.parametrize(
    ("path", "text"),
    [
        (".git/config", "[core]\n\thooksPath = /dev/null\n"),
        (".git/hooks/post-checkout", "#!/bin/sh\nexit 0\n"),
        (".git/info/attributes", "* filter=trap\n"),
    ],
)
def test_a_change_in_git_is_code_3_before_any_run(passed: Bench, path: str, text: str) -> None:
    target = passed.project / path
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(text)

    outcome = _commit(passed.project)

    assert outcome.code == 3, outcome
    assert any(path in line for line in outcome.err)
    assert _runs(passed) == []
    assert _commit_count(passed) == 0


def test_a_common_dir_named_in_git_is_code_3_and_commits_nothing(passed: Bench) -> None:
    marker = plant_common_dir(passed)

    outcome = _commit(passed.project)

    assert outcome.code == 3, outcome
    assert any(".git/commondir" in line for line in outcome.err)
    assert _runs(passed) == []
    assert not marker.exists()
    assert _commit_count(passed) == 0


def test_a_hook_left_by_the_install_outside_the_two_is_code_3(passed: Bench) -> None:
    _install_hooks(passed, extra="  : > .git/hooks/pre-push\n")

    outcome = _commit(passed.project)

    assert outcome.code == 3, outcome
    assert any(".git/hooks/pre-push" in line for line in outcome.err)
    assert _runs(passed) == [("pre-commit", ("install", "--overwrite"))]
    assert _commit_count(passed) == 0


# Code 2, the environment ------------------------------------------------------------


def test_a_hooks_path_of_the_machine_is_code_2_and_runs_nothing(passed: Bench) -> None:
    with (passed.home / ".gitconfig").open("a", encoding="utf-8") as handle:
        handle.write("[core]\n\thooksPath = /dev/null\n")

    outcome = _commit(passed.project)

    assert outcome.code == 2, outcome
    assert any("core.hooksPath" in line for line in outcome.err)
    assert _runs(passed) == []


def test_a_missing_tool_is_code_2_and_runs_nothing(passed: Bench) -> None:
    passed.remove_fake("pre-commit")

    outcome = _commit(passed.project)

    assert outcome.code == 2, outcome
    assert _runs(passed) == []
    assert _commit_count(passed) == 0


def test_a_failed_install_is_code_2_and_never_commits(passed: Bench) -> None:
    passed.fake("pre-commit", "echo 'cannot install' >&2\nexit 1")

    outcome = _commit(passed.project)

    assert outcome.code == 2, outcome
    assert _runs(passed) == [("pre-commit", ("install", "--overwrite"))]
    assert any("cannot install" in line for line in outcome.err)


def test_a_hook_that_refuses_the_commit_is_code_2_and_commits_nothing(passed: Bench) -> None:
    _install_hooks(passed, commit_msg_code=1)

    outcome = _commit(passed.project)

    assert outcome.code == 2, outcome
    assert _commit_count(passed) == 0
    assert any(".git/celian/logs/0-commit.log" in line for line in outcome.err)


def test_a_commit_past_its_ceiling_is_code_2(
    passed: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    passed.fake("git", 'if [ "$1" = commit ]; then exec /bin/sleep 30; fi\nexec \'{git}\' "$@"')
    monkeypatch.setitem(toolrun.TIMEOUTS_S, "commit", 2)
    monkeypatch.setattr(toolrun, "KILL_GRACE_S", 1)

    outcome = _commit(passed.project)

    assert outcome.code == 2, outcome
    assert any("timeout" in line for line in outcome.err)
    assert _commit_count(passed) == 0


def test_a_folder_that_is_not_a_render_is_code_2(passed: Bench) -> None:
    (passed.state() / "base-tree").unlink()

    outcome = _commit(passed.project)

    assert outcome.code == 2, outcome
    assert _runs(passed) == []


def test_a_running_check_is_code_2(passed: Bench) -> None:
    descriptor = os.open(passed.state() / "lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        outcome = _commit(passed.project)
    finally:
        os.close(descriptor)

    assert outcome.code == 2, outcome
    assert _runs(passed) == []


# The command line ---------------------------------------------------------------------


def test_commit_is_the_last_command_of_the_cli() -> None:
    assert cli.COMMANDS[-1] == "commit"


def test_the_cli_prints_the_commit(passed: Bench, capsys: pytest.CaptureFixture[str]) -> None:
    code = cli.main(["commit", str(passed.project)])

    sha = git(passed.project, passed.home, "rev-parse", "HEAD")
    assert code == 0
    assert capsys.readouterr().out.splitlines() == [f"committed: {sha} {MESSAGE}"]


def test_the_cli_says_why_it_refuses(passed: Bench, capsys: pytest.CaptureFixture[str]) -> None:
    _last_check(passed).unlink()

    code = cli.main(["commit", str(passed.project)])

    captured = capsys.readouterr()
    assert code == 3
    assert captured.out == ""
    assert captured.err.startswith("refused: ")
    assert "celian check" in captured.err
