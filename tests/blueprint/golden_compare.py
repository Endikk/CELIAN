"""Compare two file trees by name and by bytes (spec 002, T090; FR-015).

Pure functions: the golden tests call them on the real render and on small
dictionaries, to prove that a wrong tree fails and that the message names each
file. `scripts/golden/compare.sh` does the same job in the CI with `diff`.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Mapping
from pathlib import Path
from typing import Any

# Written from the commit of the blueprint: the golden repo does not hold them.
DEPENDS_ON_THE_COMMIT = frozenset({".copier-answers.yml", "celian.lock.yaml"})


def differences(
    built: Mapping[str, bytes],
    golden: Mapping[str, bytes],
    ignored: Collection[str] = DEPENDS_ON_THE_COMMIT,
) -> list[str]:
    """One line per file that differs, that the render lacks, or that it adds."""
    names = (set(built) | set(golden)) - set(ignored)
    lines: list[str] = []
    for name in sorted(names):
        if name not in built:
            lines.append(f"missing from the render: {name}")
        elif name not in golden:
            lines.append(f"only in the render: {name}")
        elif built[name] != golden[name]:
            lines.append(f"differs: {name}")
    return lines


def read_tree(root: Path, names: Iterable[str]) -> dict[str, bytes]:
    """The bytes of each of `names` under `root`."""
    return {name: (root / name).read_bytes() for name in names}


def dotted(data: Mapping[str, Any], field: str) -> Any:
    """The value at `project.name` in a loaded spec."""
    value: Any = data
    for key in field.split("."):
        value = value[key]
    return value


def values_of(data: Mapping[str, Any], field: str) -> list[str]:
    """The value of a spec field as a list of strings: a list gives its items."""
    value = dotted(data, field)
    items = value if isinstance(value, list) else [value]
    return [str(item) for item in items]


def files_matching(built: Mapping[str, bytes], pattern: str, ignored: Collection[str]) -> list[str]:
    """The files of a render whose text holds a match of the regular expression `pattern`."""
    regex = re.compile(pattern)
    return sorted(
        name
        for name, data in built.items()
        if name not in ignored and regex.search(data.decode("utf-8", errors="replace"))
    )
