"""`celian adr-write` and `celian adr-check`: the ADR of a generated project (spec 004, T010; FR-013; RS-06).

Contract: specs/004-claude-code-plugin/contracts/cli-plugin.md. Both commands
read the project first:

- `celian.spec.yaml`, checked as `celian validate` does;
- `celian.lock.yaml`, whose catalog fingerprint must be the one of the catalog
  read: an ADR cites the catalog the project was generated from (ENF-06; risk
  R2 of research/r3-entretien-adr.md);
- the questions of the interview, whose labels and effects the ADR quote.

`adr-write` writes into `docs/adr/` each ADR that the spec needs (adr.py). An
ADR already there keeps the text between its marked lines, and the rest is
rendered again. A file that is not a regular one, or whose marked lines are
broken, stops the command before anything is written. Each file goes through a
temporary file and os.replace: a link at its name is replaced, never followed
(the rule of the lock in update.py, E22-12).

`adr-check` writes nothing. Each field of the spec that needs an ADR is named
by exactly one ADR, each ADR names only such fields, the ADR of a field bears
the name of its model, and all that stands outside the marked lines equals the
render (adr_text.py). One line per gap: `error: <file>: <field>: [<rule>] ...`.

Codes: 0 done; 1 the spec is refused, a gap, or an ADR that `adr-write` cannot
rewrite; 2 the environment (folder, lock, catalog, questions).
"""

from __future__ import annotations

import os
import re
import stat
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from celian.adr import (
    ADR_FOLDER,
    AGENT_SECTIONS,
    QUOTED_QUESTIONS,
    AdrContext,
    AdrModel,
    all_model_names,
    expected_models,
    render,
)
from celian.adr_text import MarkersBroken, compare, fill, read_header, split_agent
from celian.catalog import catalog_stamp
from celian.check import check_spec
from celian.exitcodes import EXIT_ENVIRONMENT, EXIT_OK, EXIT_REFUSED
from celian.findings import ROOT_PATH, Finding, error
from celian.generate import LOCK_FILE, SPEC_COPY
from celian.questions import QuestionsUnavailable, load_interview
from celian.strict_yaml import load_document

FOLDER_SHOWN = "/".join(ADR_FOLDER)
ADR_GLOB = "ADR-*.md"
MAX_ADR_BYTES = 256 * 1024
ADR_MODE = 0o644
FULL_SHA = re.compile(r"[0-9a-f]{40}")
DIGEST = re.compile(r"[0-9a-f]{64}")
NOT_REGULAR = "not a regular file (a link, a folder or a special file)"
# The text of each section of the agent for one ADR (adr_draft.draft).
Draft = Callable[[AdrModel, AdrContext], Mapping[str, str]]


@dataclass(frozen=True)
class AdrRequest:
    project: Path
    schema: Path
    catalog: Path
    questions: Path


@dataclass(frozen=True)
class Outcome:
    """Exit code, the lines for the standard output, the lines for the error stream."""

    code: int
    out: tuple[str, ...] = ()
    err: tuple[str, ...] = ()


class Unusable(Exception):
    """The project, the lock, the catalog or the questions cannot be used: exit code 2."""


def write_adrs(request: AdrRequest, draft: Draft | None = None) -> Outcome:
    """Write the ADR; with `draft` (adr_draft.draft, lot 8), fill each section left empty."""
    try:
        loaded = _load(request)
        if isinstance(loaded, Outcome):
            return loaded
        folder = _folder(request.project)
        models = expected_models(loaded.spec)
        kept, problems = _kept_texts(folder, models)
        if problems:
            return Outcome(EXIT_REFUSED, err=tuple(one.render() for one in problems))
        folder.mkdir(parents=True, exist_ok=True)
        out: list[str] = []
        for model in models:
            text = render(model, loaded)
            blocks = _drafted(kept.get(model.name), draft, model, loaded)
            _write(folder / model.name, fill(text, blocks) if blocks is not None else text)
            out.append(f"wrote: {FOLDER_SHOWN}/{model.name}")
        out.append(f"ok: {request.project}: {len(models)} ADR written in {FOLDER_SHOWN}")
        return Outcome(EXIT_OK, tuple(out), _stale(folder, models))
    except (Unusable, OSError) as exc:
        return _environment(exc)


def check_adrs(request: AdrRequest) -> Outcome:
    try:
        loaded = _load(request)
        if isinstance(loaded, Outcome):
            return loaded
        folder = _folder(request.project)
        models = expected_models(loaded.spec)
        gaps = _gaps(folder, models, loaded)
    except (Unusable, OSError) as exc:
        return _environment(exc)
    if gaps:
        return Outcome(EXIT_REFUSED, err=tuple(one.render() for one in gaps))
    line = f"ok: {request.project}: {len(models)} ADR match the spec and the catalog"
    return Outcome(EXIT_OK, (line,))


def _environment(exc: Exception) -> Outcome:
    return Outcome(EXIT_ENVIRONMENT, err=(f"environment: {exc}",))


# What both commands read.


def _load(request: AdrRequest) -> AdrContext | Outcome:
    project = request.project
    if not project.is_dir():
        raise Unusable(f"{project}: not a folder")
    for name in (SPEC_COPY, LOCK_FILE):
        _regular(project / name, f"{name}: missing from {project}: celian generate writes it")
    checked = check_spec(project / SPEC_COPY, SPEC_COPY, request.schema, request.catalog)
    if checked.code != EXIT_OK or checked.catalog is None:
        return Outcome(checked.code, err=checked.lines)
    sha, digest = _lock(project)
    stamp = catalog_stamp(request.catalog, checked.catalog)
    if digest != stamp.sha256:
        raise Unusable(
            f"{LOCK_FILE}: catalog sha256 {digest} differs from the catalog read "
            f"({stamp.sha256}): the ADR cite the catalog the project was generated from; "
            "use the CELIAN commit that generated it, or run celian update"
        )
    try:
        interview = load_interview(request.questions)
    except QuestionsUnavailable as exc:
        raise Unusable("; ".join(exc.problems)) from exc
    missing = [one for one in QUOTED_QUESTIONS if interview.get(one) is None]
    if missing:
        names = ", ".join(missing)
        raise Unusable(f"{request.questions}: no question {names}, which the ADR quote")
    return AdrContext(checked.data, checked.catalog, interview, stamp, sha)


def _regular(path: Path, absent: str) -> None:
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError as exc:
        raise Unusable(absent) from exc
    if not stat.S_ISREG(mode):
        raise Unusable(f"{path.name}: {NOT_REGULAR}")


def _lock(project: Path) -> tuple[str, str]:
    """The commit of the blueprint and the catalog fingerprint that the lock records."""
    loaded = load_document(project / LOCK_FILE, LOCK_FILE)
    if loaded.findings:
        first = loaded.findings[0]
        raise Unusable(f"{LOCK_FILE}: {first.path}: [{first.rule}] {first.message}")
    data = loaded.data if isinstance(loaded.data, Mapping) else {}
    sha = data.get("blueprint_sha")
    if not isinstance(sha, str) or not FULL_SHA.fullmatch(sha):
        raise Unusable(f"{LOCK_FILE}: blueprint_sha is not a full commit SHA")
    catalog = data.get("catalog")
    digest = catalog.get("sha256") if isinstance(catalog, Mapping) else None
    if not isinstance(digest, str) or not DIGEST.fullmatch(digest):
        raise Unusable(
            f"{LOCK_FILE}: catalog.sha256 is missing: the lock does not date the catalog; "
            "generate the project again"
        )
    return sha, digest


def _folder(project: Path) -> Path:
    """`docs/adr/` of the project; `docs` and `docs/adr` may be missing, never a link."""
    path = project
    for part in ADR_FOLDER:
        path = path / part
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            continue
        if not stat.S_ISDIR(mode):
            shown = path.relative_to(project).as_posix()
            raise Unusable(f"{shown}: not a folder of the project (a link or a file)")
    return path


def _read(path: Path, shown: str) -> tuple[str | None, Finding | None]:
    """The text of an ADR, or the finding that keeps it from being read."""
    where = ROOT_PATH
    if not stat.S_ISREG(path.lstat().st_mode):
        return None, error(shown, where, "adr-file", f"{NOT_REGULAR}: remove it yourself")
    with path.open("rb") as handle:
        raw = handle.read(MAX_ADR_BYTES + 1)
    if len(raw) > MAX_ADR_BYTES:
        return None, error(shown, where, "adr-file", f"larger than {MAX_ADR_BYTES} bytes")
    try:
        return raw.decode("utf-8"), None
    except UnicodeDecodeError as exc:
        return None, error(shown, where, "adr-file", f"not UTF-8 at byte {exc.start}")


# adr-write.


def _kept_texts(
    folder: Path, models: Sequence[AdrModel]
) -> tuple[dict[str, dict[str, str]], list[Finding]]:
    """The text of the agent in each ADR already there, or why it cannot be kept."""
    kept: dict[str, dict[str, str]] = {}
    problems: list[Finding] = []
    for model in models:
        path = folder / model.name
        shown = f"{FOLDER_SHOWN}/{model.name}"
        if not path.is_symlink() and not path.exists():
            continue
        text, problem = _read(path, shown)
        if problem is not None or text is None:
            problems.extend([problem] if problem is not None else [])
            continue
        try:
            kept[model.name] = split_agent(text)[1]
        except MarkersBroken as exc:
            message = f"{exc}: fix the marked lines, or remove the file to write it again"
            problems.append(error(shown, model.fields[0], "adr-markers", message))
    return kept, problems


def _drafted(
    blocks: Mapping[str, str] | None, draft: Draft | None, model: AdrModel, context: AdrContext
) -> Mapping[str, str] | None:
    """The text of each section: the one already written, or else the draft when there is one."""
    if draft is None:
        return blocks
    found = blocks or {}
    drafted = draft(model, context)
    return {
        section: found[section] if found.get(section, "").strip() else drafted[section]
        for section in AGENT_SECTIONS
    }


def _write(path: Path, text: str) -> None:
    handle, name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            os.fchmod(stream.fileno(), ADR_MODE)
            stream.write(text)
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def _stale(folder: Path, models: Sequence[AdrModel]) -> tuple[str, ...]:
    """A warning for each ADR of a model that the spec no longer needs."""
    wanted = {model.name for model in models}
    return tuple(
        f"warning: {FOLDER_SHOWN}/{name}: the spec no longer needs it, "
        "and celian adr-check refuses it until it is removed"
        for name in sorted(all_model_names() - wanted)
        if (folder / name).is_symlink() or (folder / name).exists()
    )


# adr-check.


def _gaps(folder: Path, models: Sequence[AdrModel], context: AdrContext) -> list[Finding]:
    by_name = {model.name: model for model in models}
    by_fields = {frozenset(model.fields): model for model in models}
    named: dict[str, list[str]] = {field: [] for model in models for field in model.fields}
    paths = sorted(folder.glob(ADR_GLOB)) if folder.is_dir() else []
    present = {path.name for path in paths}
    found: list[Finding] = []
    for path in paths:
        shown = f"{FOLDER_SHOWN}/{path.name}"
        text, problem = _read(path, shown)
        if problem is not None or text is None:
            found.extend([problem] if problem is not None else [])
            continue
        header = read_header(text, shown)
        if header.problem is not None:
            found.append(error(shown, ROOT_PATH, "adr-header", header.problem))
            continue
        for field in header.fields:
            if field in named:
                named[field].append(shown)
            else:
                expected = ", ".join(named)
                message = f"{field} is not a field of the spec that needs an ADR ({expected})"
                found.append(error(shown, field, "adr-field", message))
        found.extend(_against_model(path.name, header.fields, text, context, shown, by_name))
        found.extend(_misnamed(path.name, header.fields, named, by_name, by_fields, present, shown))
    found.extend(_coverage(models, named))
    return found


def _against_model(
    name: str,
    fields: tuple[str, ...],
    text: str,
    context: AdrContext,
    shown: str,
    by_name: Mapping[str, AdrModel],
) -> list[Finding]:
    model = by_name.get(name)
    if model is None:
        return []
    if fields != model.fields:
        message = f"spec_fields must be {', '.join(model.fields)}, in this order"
        return [error(shown, model.fields[0], "adr-header", message)]
    return compare(model, text, context, shown)


def _misnamed(
    name: str,
    fields: tuple[str, ...],
    named: Mapping[str, list[str]],
    by_name: Mapping[str, AdrModel],
    by_fields: Mapping[frozenset[str], AdrModel],
    present: set[str],
    shown: str,
) -> list[Finding]:
    """A file that names the fields of a model whose own file is missing: a renamed ADR."""
    if name in by_name:
        return []
    known = frozenset(field for field in fields if field in named)
    owner = by_fields.get(known)
    if owner is None or owner.name in present:
        return []
    message = f"it names the fields of {owner.name}: give it that name"
    return [error(shown, owner.fields[0], "adr-name", message)]


def _coverage(models: Sequence[AdrModel], named: Mapping[str, list[str]]) -> list[Finding]:
    found: list[Finding] = []
    for model in models:
        for field in model.fields:
            files = named[field]
            if not files:
                message = f"no ADR names {field}: celian adr-write writes {model.name}"
                found.append(error(FOLDER_SHOWN, field, "adr-missing", message))
            elif len(files) > 1:
                message = f"{field} is named by {len(files)} ADR: {', '.join(files)}"
                found.append(error(FOLDER_SHOWN, field, "adr-duplicate", message))
    return found
