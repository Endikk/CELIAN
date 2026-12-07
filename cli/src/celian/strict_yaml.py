"""Read a project spec with yaml.safe_load, after a structural pass (spec 002, T025).

PyYAML keeps the last value of a duplicate key without a word. The file is
therefore composed first, without building any Python object, and the node
tree is checked for duplicate keys, aliases and merge keys. Only then does
yaml.safe_load build the data (ADR-001, condition 1; RS-07).

The same logic as scripts/catalog/catalog_yaml.py, on purpose (E4-1): the CLI
ships as a package, the catalog check runs in a hook without it.
tests/cli/test_strict_yaml_matches_catalog.py replays the refusal cases of the
catalog on both loaders.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from celian.findings import ROOT_PATH, Finding, error, pointer

MAX_BYTES = 64 * 1024
MERGE_TAG = "tag:yaml.org,2002:merge"
ALIAS_MESSAGE = "anchors and aliases are not allowed in a spec"
MERGE_MESSAGE = "merge keys (<<) are not allowed in a spec"
DEPTH_MESSAGE = "the document is nested too deeply to be read"
NEWLINE_MESSAGE = (
    'the string ends with a line break: write it on one line, or end the block with ">-" or "|-"'
)

PathParts = tuple[str | int, ...]
Located = tuple[yaml.Node, PathParts]


@dataclass(frozen=True)
class LoadedSpec:
    """The data of a file, or the findings that kept it from being read."""

    data: Any
    findings: tuple[Finding, ...]


def load_spec(path: Path, shown: str) -> LoadedSpec:
    return _load_file(path, shown, refuse_trailing_newlines=True)


def load_document(path: Path, shown: str) -> LoadedSpec:
    """The same pass for a file that a project carries and `celian update` reads back.

    `.copier-answers.yml` and `celian.lock.yaml` come from the project, so from
    any of its contributors (R-23): no alias, no merge key, no duplicate key,
    no tag beyond those of yaml.safe_load. Their strings may end with a line
    break (the C4 texts do), so that rule of the spec is left out (spec 003,
    T018).
    """
    return _load_file(path, shown, refuse_trailing_newlines=False)


def load_text(text: str, shown: str) -> LoadedSpec:
    """The same pass for YAML held inside another file: the header of a project ADR (spec 004, T010).

    The caller has read the file and bounded its size.
    """
    return _load_text(text, shown, refuse_trailing_newlines=True)


def _load_file(path: Path, shown: str, *, refuse_trailing_newlines: bool) -> LoadedSpec:
    try:
        with path.open("rb") as handle:
            raw = handle.read(MAX_BYTES + 1)
    except OSError as exc:
        return _refused(shown, "file-read", exc.strerror or str(exc))
    if len(raw) > MAX_BYTES:
        return _refused(shown, "file-size", f"the file is larger than {MAX_BYTES} bytes")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        return _refused(shown, "file-encoding", f"not UTF-8: {exc.reason} at byte {exc.start}")
    return _load_text(text, shown, refuse_trailing_newlines)


def compose_document(text: str, shown: str) -> tuple[yaml.Node | None, tuple[Finding, ...]]:
    """Compose the one document of `text` into a node tree, building no Python object.

    yaml.compose_all is recursive: a document nested a few hundred levels deep
    raises RecursionError, which becomes a `yaml-depth` finding.
    """
    try:
        roots = list(yaml.compose_all(text, Loader=yaml.SafeLoader))
    except yaml.YAMLError as exc:
        return None, (error(shown, ROOT_PATH, "yaml-syntax", _one_line(exc)),)
    except RecursionError:
        return None, (error(shown, ROOT_PATH, "yaml-depth", DEPTH_MESSAGE),)
    if not roots:
        return None, (error(shown, ROOT_PATH, "empty-document", "the file holds no YAML document"),)
    if len(roots) > 1:
        message = "the file holds more than one YAML document"
        return None, (error(shown, ROOT_PATH, "multiple-documents", message),)
    return roots[0], ()


def _load_text(text: str, shown: str, refuse_trailing_newlines: bool) -> LoadedSpec:
    root, refusals = compose_document(text, shown)
    if root is None:
        return LoadedSpec(None, refusals)
    findings = structure_findings(root, shown)
    if findings:
        return LoadedSpec(None, findings)
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        return _refused(shown, "yaml-syntax", _one_line(exc))
    except RecursionError:
        return _refused(shown, "yaml-depth", DEPTH_MESSAGE)
    if not refuse_trailing_newlines:
        return LoadedSpec(data, ())
    newlines = tuple(trailing_newline_findings(data, shown))
    return LoadedSpec(None if newlines else data, newlines)


def structure_findings(root: yaml.Node, shown: str) -> tuple[Finding, ...]:
    """Walk the node tree in document order, without recursion."""
    findings: list[Finding] = []
    seen: set[int] = set()
    stack: list[Located] = [(root, ())]
    while stack:
        node, parts = stack.pop()
        if id(node) in seen:
            findings.append(error(shown, pointer(parts), "yaml-alias", ALIAS_MESSAGE))
            continue
        seen.add(id(node))
        children, problems = _children(node, parts, shown)
        findings.extend(problems)
        stack.extend(reversed(children))
    return tuple(findings)


def _children(node: yaml.Node, parts: PathParts, shown: str) -> tuple[list[Located], list[Finding]]:
    if isinstance(node, yaml.SequenceNode):
        return [(item, (*parts, index)) for index, item in enumerate(node.value)], []
    if isinstance(node, yaml.MappingNode):
        return _mapping_children(node, parts, shown)
    return [], []


def _mapping_children(
    node: yaml.MappingNode, parts: PathParts, shown: str
) -> tuple[list[Located], list[Finding]]:
    children: list[Located] = []
    problems: list[Finding] = []
    first_lines: dict[str, int] = {}
    for key_node, value_node in node.value:
        key = str(key_node.value) if isinstance(key_node, yaml.ScalarNode) else "?"
        line = key_node.start_mark.line + 1
        here = pointer((*parts, key))
        if key_node.tag == MERGE_TAG:
            problems.append(error(shown, here, "yaml-merge-key", MERGE_MESSAGE))
        elif key in first_lines:
            message = f"duplicate key {key!r} on line {line}, first on line {first_lines[key]}"
            problems.append(error(shown, here, "duplicate-key", message))
        elif isinstance(key_node, yaml.ScalarNode):
            first_lines[key] = line
        children.append((value_node, (*parts, key)))
    return children, problems


def trailing_newline_findings(node: object, shown: str, parts: PathParts = ()) -> Iterator[Finding]:
    """Strings that end with a line break, anywhere in loaded data.

    The schema pattern cannot catch them: python-jsonschema evaluates pattern
    with re.search, and "$" also matches just before a final newline (RS-06).
    """
    if isinstance(node, str) and node.endswith(("\n", "\r")):
        yield error(shown, pointer(parts), "trailing-newline", NEWLINE_MESSAGE)
    elif isinstance(node, Mapping):
        for key, value in node.items():
            yield from trailing_newline_findings(value, shown, (*parts, str(key)))
    elif isinstance(node, list):
        for index, item in enumerate(node):
            yield from trailing_newline_findings(item, shown, (*parts, index))


def _refused(shown: str, rule: str, message: str) -> LoadedSpec:
    return LoadedSpec(None, (error(shown, ROOT_PATH, rule, message),))


def _one_line(exc: yaml.YAMLError) -> str:
    return " ".join(str(exc).split())
