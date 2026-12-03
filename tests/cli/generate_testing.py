"""Builders shared by the `celian generate` tests (spec 002, T055 to T057, T109).

The blueprint of these tests is a copy of the Copier fixture of T009
(tests/blueprint/trial/fixture), turned into a Git repository inside tmp_path.
It stands for the repository of CELIAN: `source` and `celian_root` of a
request both point at it, the way the CLI points them at the real repository.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from celian.generate import GenerateRequest
from celian_catalog_testing import REAL_CATALOG

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "tests" / "blueprint" / "trial" / "fixture"
GOLDEN_SPEC = REPO / "schema" / "examples" / "valid" / "golden.yaml"
SCHEMA = REPO / "schema" / "spec.schema.json"
MINI = "blueprints/mini"

# Written here as a literal, not imported: the tests hold the CLI to it (spec 003, D26).
CELIAN_URL = "https://github.com/Endikk/CELIAN.git"
FULL_SHA = re.compile(r"[0-9a-f]{40}")
# A closed port of the loopback: a probe that escapes the protocol rule stays on the machine.
LOOPBACK_URL = "https://127.0.0.1:9/celian.git"
PROBED_SETTINGS = ("protocol.allow", "protocol.file.allow", "core.abbrev")


@dataclass(frozen=True)
class Blueprint:
    path: Path
    sha: str


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)
    return done.stdout.strip()


def make_blueprint(
    tmp_path: Path,
    name: str = "blueprint",
    extra_config: str = "",
    extra_files: Mapping[str, str] | None = None,
) -> Blueprint:
    """Copy the fixture to a new repository, add lines to copier.yml and files."""
    path = tmp_path / name
    shutil.copytree(FIXTURE, path)
    if extra_config:
        with (path / "copier.yml").open("a", encoding="utf-8") as handle:
            handle.write(extra_config)
    for relative, text in (extra_files or {}).items():
        target = path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    git(path, "init", "-q", "-b", "main")
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", "template")
    return Blueprint(path, git(path, "rev-parse", "HEAD"))


def request(
    blueprint: Blueprint,
    destination: Path,
    spec: Path = GOLDEN_SPEC,
    **overrides: object,
) -> GenerateRequest:
    fields: dict[str, object] = {
        "spec": spec,
        "destination": destination,
        "blueprint_ref": blueprint.sha,
        "source": blueprint.path,
        "celian_root": blueprint.path,
        "schema": SCHEMA,
        "catalog": REAL_CATALOG,
    }
    fields.update(overrides)
    return GenerateRequest(**fields)  # type: ignore[arg-type]


def tree(root: Path) -> dict[str, bytes]:
    """Every file under root (Git metadata excluded) with its bytes."""
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and ".git" not in path.relative_to(root).parts
    }


@dataclass(frozen=True)
class GitView:
    """What the Git of Copier sees during a call (spec 003, T015).

    `plumbum` is the environment that Copier gives its Git, `process` the one
    of the process (dunamai and Copier's own settings read it). `settings`
    holds the Git settings read back by `git config --get`, `insteadOf` for
    the clone. The two https probes run only once `protocol.allow` reads
    `never`, so no state of the code under test lets them reach the network.
    """

    plumbum: Mapping[str, str]
    process: Mapping[str, str]
    settings: Mapping[str, str | None]
    refused_https: str | None
    public_refs: str | None


def git_view(root: Path, where: Path) -> GitView:
    from plumbum import local

    git_command = local["git"].with_cwd(where)

    def setting(key: str) -> str | None:
        code, out, _ = git_command.run(["config", "--get", key], retcode=None)
        return out.strip() if code == 0 else None

    settings = {key: setting(key) for key in PROBED_SETTINGS}
    settings["insteadOf"] = setting(f"url.{root.resolve()}.insteadOf")
    refused = refs = None
    if settings["protocol.allow"] == "never":
        _, _, refused = git_command.run(["ls-remote", LOOPBACK_URL], retcode=None)
        code, out, _ = git_command.run(["ls-remote", CELIAN_URL], retcode=None)
        refs = out if code == 0 else None
    return GitView(dict(local.env.items()), dict(os.environ), settings, refused, refs)


@dataclass(frozen=True)
class SpyCall:
    args: tuple[Any, ...]
    kwargs: Mapping[str, Any]
    git: GitView
    settings_text: str | None


@dataclass
class CopierSpy:
    """Stands in front of a function of Copier: records what it would see, then calls `real`.

    `root` is the clone that the CLI points the public address at, `where` a
    folder outside any repository, for the Git probes.
    """

    real: Callable[..., Any]
    root: Path
    where: Path
    calls: list[SpyCall] = field(default_factory=list)

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        settings = os.environ.get("COPIER_SETTINGS_PATH")
        text = Path(settings).read_text(encoding="utf-8") if settings else None
        self.calls.append(SpyCall(args, kwargs, git_view(self.root, self.where), text))
        return self.real(*args, **kwargs)
