"""Checks of the golden repo inventory (spec 002, step 6, T050).

`blueprints/saas-b2b-inventory.yaml` lists every file of `git ls-files
golden/saas-b2b` by pattern: its layer, its owner (project, blueprint or celian),
whether it becomes a template, and the variables it carries. The checks here
are pure functions over the inventory, the file list and a reader of file
contents, so that the test module can run each one on the real data and on a
small broken inventory to prove that it fails when it should.

Rules (spec 002, FR-012 and FR-013; research RS-02 and RS-05):

- every file has one pattern, the first one that matches; a pattern that is
  the first match of no file is dead and is refused;
- the layer follows the path: `local/` gives local, `gcp/` gives gcp, the rest
  is common;
- a template names at least one declared variable; a file that is not a
  template names none;
- a file whose content holds the value of a scanned variable is a template
  that names it, or says in `literal` why the value stays, or in `neutralize`
  how the golden changes before it is templated;
- a template that names a scanned variable holds a value of it;
- a template whose content has Jinja syntax of its own (`{{`, `{%`, `{#`) is
  marked `raw`; a file marked `raw` has some;
- a file owned by `celian` stays in CELIAN, is never rendered, and is skipped by
  the scans of values;
- a file that holds an image digest and is a template comes with a
  `digest_extraction` (RS-02: a digest never lives in a `.jinja` file);
- a value shared through platform.yaml that is repeated in files that carry a
  digest is a constant of the blueprint, listed with its files.
"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
INVENTORY_PATH = REPO_ROOT / "blueprints" / "saas-b2b-inventory.yaml"
GOLDEN_ROOT = "golden/saas-b2b"

LAYERS = ("common", "local", "gcp")
OWNERS = ("project", "blueprint", "celian")
TARGETS = ("local", "gcp")
PROFILES = ("lite", "standard")
ORIGINS = ("spec", "derived")
SCAN_SCOPES = ("all", "common-always")

PATTERN_KEYS = {
    "paths",
    "layer",
    "owner",
    "template",
    "variables",
    "why",
    "when_targets",
    "only_profile",
    "raw",
    "digest_extraction",
    "literal",
    "neutralize",
    "rendered_as",
}
PATTERN_REQUIRED = ("paths", "layer", "owner", "template", "why")
VARIABLE_KEYS = {"origin", "spec_field", "golden_value", "scan", "scan_scope", "why"}
VARIABLE_REQUIRED = ("origin", "golden_value", "why")
SHARED_KEYS = {"value", "needle", "files", "decision", "why"}

DIGEST = re.compile(r"@sha256:[0-9a-f]{64}")
FOREIGN_SYNTAX = re.compile(r"\{\{|\{%|\{#")

Reader = Callable[[str], str]


def load_inventory(path: Path = INVENTORY_PATH) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle)
    if not isinstance(loaded, dict):
        raise ValueError(f"{path}: the inventory must be a mapping")
    return loaded


def golden_files(root: Path = REPO_ROOT) -> list[str]:
    """Paths of `git ls-files golden/saas-b2b`, relative to the golden root."""
    done = subprocess.run(
        ["git", "ls-files", "-z", GOLDEN_ROOT],
        cwd=root,
        check=True,
        capture_output=True,
    )
    prefix = GOLDEN_ROOT + "/"
    names = done.stdout.decode("utf-8").split("\0")
    return sorted(name[len(prefix):] for name in names if name.startswith(prefix))


def golden_reader(root: Path = REPO_ROOT) -> Reader:
    """Read a golden file as text; the golden holds no binary file."""
    cache: dict[str, str] = {}

    def read(path: str) -> str:
        if path not in cache:
            data = (root / GOLDEN_ROOT / path).read_bytes()
            cache[path] = data.decode("utf-8", errors="replace")
        return cache[path]

    return read


def glob_regex(glob: str) -> re.Pattern[str]:
    """`**/` is any number of directories, `**` anything, `*` a name part."""
    out: list[str] = []
    i = 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif glob.startswith("**", i):
            out.append(".*")
            i += 2
        elif glob[i] == "*":
            out.append("[^/]*")
            i += 1
        elif glob[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(glob[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def path_layer(path: str) -> str:
    first = path.split("/", 1)[0]
    return first if first in ("local", "gcp") else "common"


def patterns_of(inventory: dict[str, Any]) -> list[dict[str, Any]]:
    patterns = inventory.get("patterns")
    return patterns if isinstance(patterns, list) else []


def variables_of(inventory: dict[str, Any]) -> dict[str, dict[str, Any]]:
    variables = inventory.get("variables")
    return variables if isinstance(variables, dict) else {}


def classify(files: Iterable[str], inventory: dict[str, Any]) -> dict[str, int | None]:
    """The index of the first pattern that matches each file, or None."""
    compiled = [
        [glob_regex(glob) for glob in pattern.get("paths", [])]
        for pattern in patterns_of(inventory)
    ]
    result: dict[str, int | None] = {}
    for path in files:
        result[path] = next(
            (
                index
                for index, regexes in enumerate(compiled)
                if any(regex.match(path) for regex in regexes)
            ),
            None,
        )
    return result


def shape_problems(inventory: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    extra = set(inventory) - {"version", "source", "variables", "shared_values", "patterns", "rendered_only"}
    if extra:
        problems.append(f"unknown top-level keys: {sorted(extra)}")
    if inventory.get("version") != 1:
        problems.append("version must be 1")
    if inventory.get("source") != GOLDEN_ROOT:
        problems.append(f"source must be {GOLDEN_ROOT}")
    variables = inventory.get("variables")
    if not isinstance(variables, dict):
        problems.append("variables must be a mapping")
    else:
        for name, entry in variables.items():
            problems.extend(_variable_shape(str(name), entry))
    shared = inventory.get("shared_values", {})
    if not isinstance(shared, dict):
        problems.append("shared_values must be a mapping")
    else:
        for name, entry in shared.items():
            problems.extend(_shared_shape(str(name), entry))
    patterns = inventory.get("patterns")
    if not isinstance(patterns, list) or not patterns:
        problems.append("patterns must be a non-empty list")
    else:
        for index, pattern in enumerate(patterns):
            problems.extend(_pattern_shape(index, pattern))
    return problems


def _variable_shape(name: str, entry: Any) -> list[str]:
    where = f"variable {name}"
    if not isinstance(entry, dict):
        return [f"{where}: must be a mapping"]
    problems = [f"{where}: unknown keys {sorted(set(entry) - VARIABLE_KEYS)}"] if set(entry) - VARIABLE_KEYS else []
    problems += [f"{where}: missing {key}" for key in VARIABLE_REQUIRED if key not in entry]
    if entry.get("origin") not in ORIGINS:
        problems.append(f"{where}: origin must be one of {ORIGINS}")
    if entry.get("scan_scope", "all") not in SCAN_SCOPES:
        problems.append(f"{where}: scan_scope must be one of {SCAN_SCOPES}")
    scan = entry.get("scan")
    if scan is not None:
        try:
            re.compile(scan)
        except (re.error, TypeError) as error:
            problems.append(f"{where}: scan is not a regular expression ({error})")
    elif "scan_scope" in entry:
        problems.append(f"{where}: scan_scope without scan")
    return problems


def _shared_shape(name: str, entry: Any) -> list[str]:
    where = f"shared value {name}"
    if not isinstance(entry, dict):
        return [f"{where}: must be a mapping"]
    problems = [f"{where}: unknown keys {sorted(set(entry) - SHARED_KEYS)}"] if set(entry) - SHARED_KEYS else []
    problems += [f"{where}: missing {key}" for key in SHARED_KEYS if key not in entry]
    if entry.get("decision") != "constant":
        problems.append(f"{where}: decision must be constant")
    files = entry.get("files")
    if not isinstance(files, list) or not files:
        problems.append(f"{where}: files must be a non-empty list")
    return problems


def _pattern_shape(index: int, pattern: Any) -> list[str]:
    where = f"pattern {index}"
    if not isinstance(pattern, dict):
        return [f"{where}: must be a mapping"]
    if isinstance(pattern.get("paths"), list) and pattern["paths"]:
        where = f"pattern {index} ({pattern['paths'][0]})"
    problems = [f"{where}: unknown keys {sorted(set(pattern) - PATTERN_KEYS)}"] if set(pattern) - PATTERN_KEYS else []
    problems += [f"{where}: missing {key}" for key in PATTERN_REQUIRED if key not in pattern]
    paths = pattern.get("paths")
    if not (isinstance(paths, list) and paths and all(isinstance(p, str) and p for p in paths)):
        problems.append(f"{where}: paths must be a non-empty list of globs")
    if pattern.get("layer") not in LAYERS:
        problems.append(f"{where}: layer must be one of {LAYERS}")
    if pattern.get("owner") not in OWNERS:
        problems.append(f"{where}: owner must be project, blueprint or celian, nothing else")
    if pattern.get("owner") == "celian" and (pattern.get("template") or pattern.get("variables")):
        problems.append(f"{where}: a file that stays in celian is never rendered, so it is no template and names no variable")
    if not isinstance(pattern.get("template"), bool):
        problems.append(f"{where}: template must be true or false")
    if not isinstance(pattern.get("variables", []), list):
        problems.append(f"{where}: variables must be a list")
    if not (isinstance(pattern.get("why"), str) and pattern["why"].strip()):
        problems.append(f"{where}: why must say in a sentence why the file is ranked so")
    targets = pattern.get("when_targets", [])
    if not (isinstance(targets, list) and all(t in TARGETS for t in targets)):
        problems.append(f"{where}: when_targets must be a list of {TARGETS}")
    if pattern.get("only_profile", "standard") not in PROFILES:
        problems.append(f"{where}: only_profile must be one of {PROFILES}")
    if not isinstance(pattern.get("raw", False), bool):
        problems.append(f"{where}: raw must be true or false")
    for key in ("digest_extraction", "literal", "neutralize", "rendered_as"):
        if key in pattern and not (isinstance(pattern[key], str) and pattern[key].strip()):
            problems.append(f"{where}: {key} must be a sentence")
    if "literal" in pattern and "neutralize" in pattern:
        problems.append(f"{where}: literal and neutralize exclude each other")
    return problems


def coverage_problems(files: Iterable[str], inventory: dict[str, Any]) -> list[str]:
    matched = classify(files, inventory)
    return [f"no pattern covers {path}" for path, index in matched.items() if index is None]


def dead_pattern_problems(files: Iterable[str], inventory: dict[str, Any]) -> list[str]:
    used = {index for index in classify(files, inventory).values() if index is not None}
    return [
        f"pattern {index} ({pattern.get('paths', ['?'])[0]}) is the first match of no file"
        for index, pattern in enumerate(patterns_of(inventory))
        if index not in used
    ]


def _owned(files: Iterable[str], inventory: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    patterns = patterns_of(inventory)
    return [
        (path, patterns[index])
        for path, index in classify(files, inventory).items()
        if index is not None
    ]


def layer_problems(files: Iterable[str], inventory: dict[str, Any]) -> list[str]:
    return [
        f"{path}: the path gives layer {path_layer(path)}, the inventory says {pattern.get('layer')}"
        for path, pattern in _owned(files, inventory)
        if pattern.get("layer") != path_layer(path)
    ]


def template_problems(inventory: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    declared = variables_of(inventory)
    used: set[str] = set()
    for index, pattern in enumerate(patterns_of(inventory)):
        where = f"pattern {index} ({(pattern.get('paths') or ['?'])[0]})"
        names = pattern.get("variables", [])
        used.update(names)
        if pattern.get("template") is True and not names:
            problems.append(f"{where}: a template names no variable")
        if pattern.get("template") is False and names:
            problems.append(f"{where}: a file that is not a template names variables {names}")
        problems.extend(
            f"{where}: variable {name} is not declared" for name in names if name not in declared
        )
    problems.extend(f"variable {name} is declared and no pattern uses it" for name in declared if name not in used)
    return problems


def _scope_applies(variable: dict[str, Any], pattern: dict[str, Any]) -> bool:
    if variable.get("scan_scope", "all") == "common-always":
        return pattern.get("layer") == "common" and not pattern.get("when_targets")
    return True


def value_problems(files: Iterable[str], inventory: dict[str, Any], read: Reader) -> list[str]:
    """Both directions between the scanned values and the templates."""
    problems: list[str] = []
    for name, variable in variables_of(inventory).items():
        scan = variable.get("scan")
        if scan is None:
            continue
        regex = re.compile(scan)
        for path, pattern in _owned(files, inventory):
            if pattern.get("owner") == "celian" or not _scope_applies(variable, pattern):
                continue
            holds = regex.search(read(path)) is not None
            names = name in pattern.get("variables", [])
            if holds and not (pattern.get("template") and names) and not (
                pattern.get("literal") or pattern.get("neutralize")
            ):
                problems.append(f"{path}: holds a value of {name} and is neither a template that names it nor justified by literal or neutralize")
            if names and pattern.get("template") and not holds:
                problems.append(f"{path}: is a template that names {name} and holds no value of it")
    return problems


def raw_problems(files: Iterable[str], inventory: dict[str, Any], read: Reader) -> list[str]:
    problems: list[str] = []
    for path, pattern in _owned(files, inventory):
        if pattern.get("template") is not True:
            if pattern.get("raw"):
                problems.append(f"{path}: raw on a file that is not a template")
            continue
        foreign = FOREIGN_SYNTAX.search(read(path)) is not None
        if foreign and not pattern.get("raw"):
            problems.append(f"{path}: a template whose content has Jinja syntax of its own must be marked raw")
        if pattern.get("raw") and not foreign:
            problems.append(f"{path}: marked raw and holds no Jinja syntax of its own")
    return problems


def digest_problems(files: Iterable[str], inventory: dict[str, Any], read: Reader) -> list[str]:
    return [
        f"{path}: holds an image digest and is a template, with no digest_extraction"
        for path, pattern in _owned(files, inventory)
        if pattern.get("template") is True
        and not pattern.get("digest_extraction")
        and DIGEST.search(read(path)) is not None
    ] + [
        f"{path}: digest_extraction on a file that holds no image digest"
        for path, pattern in _owned(files, inventory)
        if pattern.get("digest_extraction") and DIGEST.search(read(path)) is None
    ]


def shared_value_problems(files: Iterable[str], inventory: dict[str, Any], read: Reader) -> list[str]:
    problems: list[str] = []
    known = set(files)
    owned = dict(_owned(known, inventory))
    for name, entry in inventory.get("shared_values", {}).items():
        needle = re.compile(entry["needle"])
        for path in entry["files"]:
            if path not in known:
                problems.append(f"shared value {name}: {path} is not a golden file")
                continue
            if not needle.search(read(path)):
                problems.append(f"shared value {name}: {path} does not hold {entry['needle']}")
            if owned.get(path, {}).get("template") is True:
                problems.append(f"shared value {name}: {path} is a template, the value is a constant")
    return problems


def all_problems(files: list[str], inventory: dict[str, Any], read: Reader) -> list[str]:
    return [
        *shape_problems(inventory),
        *coverage_problems(files, inventory),
        *dead_pattern_problems(files, inventory),
        *layer_problems(files, inventory),
        *template_problems(inventory),
        *value_problems(files, inventory, read),
        *raw_problems(files, inventory, read),
        *digest_problems(files, inventory, read),
        *shared_value_problems(files, inventory, read),
    ]


def reserved_path_problems(files: Iterable[str], inventory: dict[str, Any], codeowners: str) -> list[str]:
    """A path that CODEOWNERS reserves to the team holds what the user writes.

    A copier update must not overwrite it, so every file under such a path is
    owned by the project (_skip_if_exists).
    """
    reserved = [
        fields[0].lstrip("/")
        for line in codeowners.splitlines()
        if (fields := line.split("#")[0].split()) and fields[0].startswith("/") and fields[0].endswith("/")
    ]
    return [
        f"{path}: CODEOWNERS reserves it to the team, so the project owns it, not the {pattern.get('owner')}"
        for path, pattern in _owned(files, inventory)
        if pattern.get("owner") != "project" and any(path.startswith(prefix) for prefix in reserved)
    ]
