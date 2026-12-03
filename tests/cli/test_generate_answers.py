"""The answers file names CELIAN and the commit, never the machine (spec 003, T015; FR-011; D26, RS-05).

G1 to G5 of specs/003-validation-pipeline/research/r2-mise-a-jour.md, Q7 (G6
is in tests/blueprint/test_golden_equals_render.py). `celian update` reads
`.copier-answers.yml` back (contracts/cli-update.md): `_src_path` must be the
public address of CELIAN and `_commit` the full SHA of the commit rendered.
For the length of each Copier call, the CLI points that address at its own
clone, allows the `file` protocol only, keeps the Git settings of the machine
and of a running hook out, and gives Copier a cache of its own (ADR-020,
line 61).

No test reaches the network: the https probes of generate_testing.git_view
run only once Git reads `protocol.allow=never`, and the one address that
would leave the clone is a closed port of the loopback.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest
import yaml
from celian import copier_run
from celian import generate as generate_module
from generate_testing import (
    CELIAN_URL,
    FULL_SHA,
    Blueprint,
    CopierSpy,
    git,
    make_blueprint,
    request,
)

pytestmark = pytest.mark.usefixtures("isolated_environment")

REDIRECTIONS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")


@pytest.fixture
def blueprint(tmp_path: Path) -> Blueprint:
    return make_blueprint(tmp_path)


def _generate(blueprint: Blueprint, destination: Path, **overrides: object) -> int:
    return generate_module.generate(request(blueprint, destination, **overrides))


def _answers(project: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load(
        (project / ".copier-answers.yml").read_text(encoding="utf-8")
    )
    return loaded


def _lock_sha(project: Path) -> str:
    lock = yaml.safe_load((project / "celian.lock.yaml").read_text(encoding="utf-8"))
    return str(lock["blueprint_sha"])


def _spy(monkeypatch: pytest.MonkeyPatch, blueprint: Blueprint, where: Path) -> CopierSpy:
    spy = CopierSpy(copier_run.run_copy, blueprint.path, where)
    monkeypatch.setattr(copier_run, "run_copy", spy)
    return spy


# G1: the source is the public address, and no path of the machine is written.


def test_the_source_in_the_answers_file_is_the_public_address_of_celian(
    blueprint: Blueprint, tmp_path: Path
) -> None:
    assert _generate(blueprint, tmp_path / "out") == 0

    assert _answers(tmp_path / "out")["_src_path"] == CELIAN_URL


def test_the_answers_file_names_no_path_of_the_machine(
    blueprint: Blueprint, tmp_path: Path
) -> None:
    assert _generate(blueprint, tmp_path / "out") == 0

    text = (tmp_path / "out" / ".copier-answers.yml").read_text(encoding="utf-8")
    places = {tmp_path, tmp_path.resolve(), blueprint.path, blueprint.path.resolve(), Path.home()}
    assert [str(place) for place in places if str(place) in text] == []


# G2: the full SHA, the one of the lock. core.abbrev=no is measured on macOS
# only (R2, Q4): this test holds it on the Git of the CI runners.


def test_the_commit_in_the_answers_file_is_the_full_sha_of_the_lock(
    blueprint: Blueprint, tmp_path: Path
) -> None:
    assert _generate(blueprint, tmp_path / "out") == 0

    commit = _answers(tmp_path / "out")["_commit"]
    assert FULL_SHA.fullmatch(commit), commit
    assert commit == _lock_sha(tmp_path / "out") == blueprint.sha


def test_after_a_tag_the_commit_names_the_tag_and_the_full_sha(tmp_path: Path) -> None:
    blueprint = make_blueprint(tmp_path)
    git(blueprint.path, "tag", "v0.1.0")
    (blueprint.path / "docs" / "later.md").write_text("later\n", encoding="utf-8")
    git(blueprint.path, "add", "-A")
    git(blueprint.path, "commit", "-q", "-m", "later")
    later = git(blueprint.path, "rev-parse", "HEAD")

    assert _generate(blueprint, tmp_path / "tagged") == 0
    assert _generate(blueprint, tmp_path / "later", blueprint_ref=later) == 0

    assert _answers(tmp_path / "tagged")["_commit"] == "v0.1.0"
    assert _answers(tmp_path / "later")["_commit"] == f"v0.1.0-1-g{later}"


# G3: the Git context of the call, and the cache of Copier.


def test_copier_runs_with_the_git_settings_of_the_cli(
    blueprint: Blueprint, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spy = _spy(monkeypatch, blueprint, tmp_path)

    assert _generate(blueprint, tmp_path / "out") == 0

    seen = spy.calls[0].git
    assert seen.settings == {
        "protocol.allow": "never",
        "protocol.file.allow": "always",
        "core.abbrev": "no",
        "insteadOf": CELIAN_URL,
    }
    assert seen.plumbum.get("GIT_CONFIG_GLOBAL") == os.devnull
    assert seen.plumbum.get("GIT_CONFIG_NOSYSTEM") == "1"


def test_copier_gets_a_cache_of_its_own_removed_after_the_call(
    blueprint: Blueprint, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    host_cache = tmp_path / "host-cache"
    host_cache.mkdir()
    monkeypatch.setenv("COPIER_CACHE_DIR", str(host_cache))
    spy = _spy(monkeypatch, blueprint, tmp_path)

    assert _generate(blueprint, tmp_path / "out") == 0

    used = spy.calls[0].git.process.get("COPIER_CACHE_DIR")
    assert used is not None
    assert Path(used) != host_cache
    assert not Path(used).exists()
    assert list(host_cache.iterdir()) == []
    assert os.environ["COPIER_CACHE_DIR"] == str(host_cache)


def test_an_inherited_git_dir_reaches_neither_copier_nor_the_process(
    blueprint: Blueprint, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from plumbum import local

    # Another tree, so another commit: the SHA asked is not in the decoy.
    decoy = make_blueprint(tmp_path, "decoy", extra_files={"decoy.txt": "decoy\n"})
    assert decoy.sha != blueprint.sha
    inherited = {
        "GIT_DIR": str(decoy.path / ".git"),
        "GIT_WORK_TREE": str(decoy.path),
        "GIT_INDEX_FILE": str(decoy.path / ".git" / "index"),
    }
    for name, value in inherited.items():
        monkeypatch.setenv(name, value)
        local.env[name] = value
    spy = _spy(monkeypatch, blueprint, tmp_path)

    code = _generate(blueprint, tmp_path / "out")

    assert code == 0
    # Under GIT_DIR, Copier does not see a Git repository in the blueprint and
    # renders its working tree without a commit: no `_commit` then.
    assert _answers(tmp_path / "out").get("_commit") == blueprint.sha
    seen = spy.calls[0].git
    assert [name for name in REDIRECTIONS if name in seen.plumbum or name in seen.process] == []
    assert os.environ["GIT_DIR"] == inherited["GIT_DIR"]
    assert local.env["GIT_DIR"] == inherited["GIT_DIR"]


# G4: the clone of Lucas sits under a folder whose name has an accent.


def test_a_clone_under_a_folder_with_a_space_and_an_accent_renders(tmp_path: Path) -> None:
    blueprint = make_blueprint(tmp_path, "Dév elop/celian")

    assert _generate(blueprint, tmp_path / "out") == 0

    answers = _answers(tmp_path / "out")
    assert answers["_src_path"] == CELIAN_URL
    assert answers["_commit"] == blueprint.sha


# G5: no network, the file protocol only.


def test_the_git_of_copier_refuses_https_and_reads_the_public_address_from_the_clone(
    blueprint: Blueprint, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spy = _spy(monkeypatch, blueprint, tmp_path)

    assert _generate(blueprint, tmp_path / "out") == 0

    seen = spy.calls[0].git
    assert seen.settings["protocol.allow"] == "never"
    assert "not allowed" in (seen.refused_https or "")
    assert f"{blueprint.sha}\trefs/heads/main" in (seen.public_refs or "")
