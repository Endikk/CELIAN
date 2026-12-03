"""Read the `copier.yml` of a blueprint and the entries of a Git listing (spec 002; ADR-002, condition 6).

A search in the raw text of `copier.yml` misses a key written with an escape
(`"\\x5ftasks"`) and a tag set by a `%TAG` directive. The file is therefore
composed by the strict loader, which builds no Python object, and the node
tree is checked: a top-level key that starts with `_` must be on a white list,
and no node carries a tag that is not a standard YAML tag (so no `!include`).
`_subdirectory` is read in the same tree.

The white list is the set of the options that the `copier.yml` at the root of
the repository sets. A new option is a decision, so it is added here and in a
test, not accepted by default.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PureWindowsPath

import yaml

from celian.findings import Finding
from celian.strict_yaml import compose_document, structure_findings

ALLOWED_KEYS = frozenset({"_subdirectory", "_skip_if_exists"})
_YAML_PREFIX = "tag:yaml.org,2002:"
# Closed list: the tags the strict loader composes for a plain `copier.yml`.
# A tag that only shares the prefix (`!!python/object/apply:...`, `!!binary`,
# `!!set`) is refused; timestamp is left out, no blueprint needs a date.
STANDARD_TAGS = frozenset(
    _YAML_PREFIX + name for name in ("str", "int", "float", "bool", "null", "seq", "map")
)
STRING_TAG = _YAML_PREFIX + "str"
SUBDIRECTORY_KEY = "_subdirectory"
ROOT_FOLDER = "."
SHOWN = "copier.yml"

SPECIAL_MODES = {"120000": "symbolic link", "160000": "submodule"}


@dataclass(frozen=True)
class CopierConfig:
    """The folder that Copier renders, and what the config does that a blueprint must not."""

    subdirectory: str
    problems: tuple[str, ...]


def read_config(text: str) -> CopierConfig:
    root, refusals = compose_document(text, SHOWN)
    if root is None:
        return CopierConfig(ROOT_FOLDER, tuple(_described(item) for item in refusals))
    problems = [_described(item) for item in structure_findings(root, SHOWN)]
    problems.extend(_tag_problems(root))
    subdirectory = ROOT_FOLDER
    if not isinstance(root, yaml.MappingNode):
        problems.append("is not a mapping at its top level")
    else:
        key_problems, subdirectory = _key_problems(root)
        problems.extend(key_problems)
    return CopierConfig(subdirectory, tuple(dict.fromkeys(problems)))


def special_entries(listing: str) -> list[tuple[str, str]]:
    """The links and the submodules of a `git ls-tree -r -z` or `git ls-files -s -z` listing.

    Both formats start a record with the mode and put the path after a tab.
    With -z, Git does not quote a name, whatever its characters.
    """
    found: list[tuple[str, str]] = []
    for record in listing.split("\0"):
        meta, _, path = record.partition("\t")
        kind = SPECIAL_MODES.get(meta.split()[0]) if meta.split() else None
        if kind is not None:
            found.append((kind, path))
    return found


def _described(finding: Finding) -> str:
    return f"is refused at {finding.path} [{finding.rule}]: {finding.message}"


def _tag_problems(root: yaml.Node) -> list[str]:
    problems: list[str] = []
    seen: set[int] = set()
    stack: list[yaml.Node] = [root]
    while stack:
        node = stack.pop()
        if id(node) in seen:
            continue
        seen.add(id(node))
        if node.tag not in STANDARD_TAGS:
            problems.append(f"uses the tag {node.tag}")
        if isinstance(node, yaml.SequenceNode):
            stack.extend(node.value)
        elif isinstance(node, yaml.MappingNode):
            for key_node, value_node in node.value:
                stack.extend((key_node, value_node))
    return problems


def _key_problems(root: yaml.MappingNode) -> tuple[list[str], str]:
    problems: list[str] = []
    subdirectory = ROOT_FOLDER
    for key_node, value_node in root.value:
        if not isinstance(key_node, yaml.ScalarNode):
            problems.append("has a top-level key that is not a scalar")
            continue
        key = str(key_node.value)
        if key.startswith("_") and key not in ALLOWED_KEYS:
            problems.append(f"sets {key}")
        elif key == SUBDIRECTORY_KEY:
            reason = _subdirectory_refusal(value_node)
            if reason is not None:
                problems.append(f"sets {key} to {reason}")
            elif isinstance(value_node, yaml.ScalarNode):
                subdirectory = str(value_node.value).strip("/") or ROOT_FOLDER
    return problems, subdirectory


def _subdirectory_refusal(node: yaml.Node) -> str | None:
    if not isinstance(node, yaml.ScalarNode) or node.tag != STRING_TAG:
        return "something that is not a string"
    value = str(node.value)
    if value.startswith(("/", "\\")) or PureWindowsPath(value).is_absolute():
        return "an absolute path"
    if ".." in re.split(r"[/\\]", value):
        return "a path with a .. segment"
    return None
