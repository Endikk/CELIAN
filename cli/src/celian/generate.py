"""`celian generate`: render a project from a spec (spec 002, T060; FR-011, FR-018, FR-019; SC-003).

Order: the guards, then the validation and the resolution, then the rendering.
The rendering is atomic: Copier renders into a folder next to the destination,
the spec is copied and the lock written there, Git is initialised there and
the tree of the render recorded in `.git/celian/base-tree` (spec 004, T013:
every file is staged, nothing is committed), and only then does the folder take
the name of the destination. A failure at any point removes the folder and
leaves the destination as it was. Nothing is written before the guards and
the validation pass.

Exit codes are those of `validate`: 1 when the spec is refused, 2 when the
environment, a guard, the destination or Copier refuses.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from celian import copier_run, guards, project_tree
from celian.catalog import Catalog, CatalogStamp, catalog_stamp
from celian.check import check_spec
from celian.exitcodes import EXIT_ENVIRONMENT, EXIT_OK
from celian.gitrun import GitFailed, run_git
from celian.resolve import Resolution

SPEC_COPY = "celian.spec.yaml"
LOCK_FILE = "celian.lock.yaml"
LOCK_HEADER = (
    "# Written by `celian generate` and `celian update`. It records the blueprint commit,\n"
    "# the catalog read (fingerprint and latest verification) and the options resolved\n"
    "# from it. It depends on the commit, like .copier-answers.yml.\n"
)


@dataclass(frozen=True)
class GenerateRequest:
    """What `generate` needs. `source` is the blueprint, `celian_root` the repository of CELIAN.

    The CLI sets both to the repository that carries it. The guard refuses any
    `source` that is not `celian_root`. `extra_data` adds to the data of Copier
    (the C4 diagrams, wired by the caller).
    """

    spec: Path
    destination: Path
    blueprint_ref: str | None
    source: Path
    celian_root: Path
    schema: Path
    catalog: Path
    extra_data: Mapping[str, Any] = field(default_factory=dict)


class Steps:
    """Print the duration of each step as it ends (FR-019)."""

    @contextmanager
    def step(self, name: str) -> Iterator[None]:
        started = time.perf_counter()
        yield
        print(f"step {name}: {time.perf_counter() - started:.3f} s")


def generate(request: GenerateRequest) -> int:
    steps = Steps()
    with steps.step("guards"):
        sha, refusals = _guard(request)
    if refusals:
        return _refused(refusals)
    shown = str(request.spec)
    with steps.step("validate"):
        checked = check_spec(request.spec, shown, request.schema, request.catalog)
    for line in checked.lines:
        print(line, file=sys.stderr)
    if checked.code != EXIT_OK or checked.resolution is None or checked.catalog is None:
        return checked.code
    try:
        _render_atomically(request, sha, checked.data, checked.resolution, checked.catalog, steps)
    except (copier_run.RenderFailed, GitFailed, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ENVIRONMENT
    print(f"ok: {shown}: generated {request.destination}, blueprint {sha}")
    return EXIT_OK


def default_blueprint_ref(source: Path) -> str:
    """The SHA of HEAD of the repository that carries the CLI."""
    return run_git(source, "rev-parse", "HEAD")


def _guard(request: GenerateRequest) -> tuple[str, list[str]]:
    refusals = guards.environment_refusals()
    try:
        ref = request.blueprint_ref or default_blueprint_ref(request.source)
    except GitFailed as exc:
        return "", [*refusals, f"cannot read HEAD of {request.source}: {exc}"]
    ref_problems = guards.ref_refusals(ref)
    source_problems = guards.source_refusals(request.source, request.celian_root)
    refusals.extend([*ref_problems, *source_problems])
    if not ref_problems and not source_problems:
        refusals.extend(guards.execution_refusals(request.source, ref.lower()))
    refusals.extend(guards.destination_refusals(request.destination))
    return ref.lower(), refusals


def _refused(refusals: list[str]) -> int:
    for line in refusals:
        print(f"environment: {line}", file=sys.stderr)
    return EXIT_ENVIRONMENT



def _render_atomically(
    request: GenerateRequest,
    sha: str,
    spec_data: Mapping[str, Any],
    resolution: Resolution,
    catalog: Catalog,
    steps: Steps,
) -> None:
    destination = request.destination
    holder = Path(
        tempfile.mkdtemp(prefix=f".{destination.name}.celian-", dir=destination.parent)
    )
    staged = holder / "project"
    try:
        data = copier_run.copier_data(spec_data, resolution, request.extra_data)
        with steps.step("render"):
            copier_run.render(request.source, staged, sha, data)
        with steps.step("copy-spec"):
            (staged / SPEC_COPY).write_bytes(request.spec.read_bytes())
        with steps.step("write-lock"):
            stamp = catalog_stamp(request.catalog, catalog)
            text = lock_text(sha, spec_data, resolution, stamp)
            (staged / LOCK_FILE).write_text(text, encoding="utf-8")
        with steps.step("git-init"):
            run_git(staged, "init", "-q", "-b", "main")
        with steps.step("base-tree"):
            project_tree.record_base_tree(staged)
        _take_the_name(staged, destination)
    finally:
        shutil.rmtree(holder, ignore_errors=True)


def _take_the_name(staged: Path, destination: Path) -> None:
    if destination.is_dir():
        destination.rmdir()
    staged.rename(destination)


def lock_text(
    sha: str, spec_data: Mapping[str, Any], resolution: Resolution, catalog: CatalogStamp
) -> str:
    lock = {
        "blueprint_sha": sha,
        "schema_version": spec_data["schema_version"],
        "catalog": {"sha256": catalog.sha256, "verified_on": catalog.verified_on},
        "bricks": [
            {
                "brick": one.brick,
                "target": one.target,
                "mode": one.mode,
                "service": one.service,
                "version": one.version,
                "verified_on": one.verified_on,
                "companions": [
                    {"service": item.service, "version": item.version} for item in one.companions
                ],
            }
            for one in resolution.bricks
        ],
    }
    return LOCK_HEADER + yaml.safe_dump(lock, sort_keys=False, allow_unicode=True)
