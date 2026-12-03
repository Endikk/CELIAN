"""The golden file as a render of another spec holds it (spec 002, T079; spec 003, T007; FR-003, FR-004).

The golden repo is the render of `golden.yaml`. A render of another spec holds
the same file once the golden value of each variable of its pattern is replaced
by the value of that spec, with the `scan` expression that the inventory gives
for the variable (the golden holds `saas-b2b`, `celian-golden-example`,
`europe-west9`, `celian-owners/saas-b2b`). Shared by the tests of the gcp layer
and of `k8s/`.
"""

from __future__ import annotations

import re
from typing import Any

from inventory_support import GOLDEN_ROOT, REPO_ROOT, variables_of


def spec_values(spec: dict[str, Any]) -> dict[str, str]:
    """The value that each variable of the inventory takes in a render of this spec."""
    project = spec["project"]
    return {
        "project_name": project["name"],
        "owners": " ".join(project["owners"]),
        "gcp_project_id": spec["gcp"]["project_id"],
        "gcp_region": spec["gcp"]["region"],
        "repository": project["repository"],
    }


def golden_text_for(golden: str, pattern: dict[str, Any], values: dict[str, str], inventory: dict[str, Any]) -> bytes:
    """The golden file, with the golden value of each variable of the pattern replaced by the spec's."""
    data = (REPO_ROOT / GOLDEN_ROOT / golden).read_bytes()
    if not pattern.get("template"):
        return data
    text = data.decode("utf-8")
    variables = variables_of(inventory)
    for name in pattern.get("variables", []):
        if name not in values:
            continue
        replacement = values[name]
        text = re.sub(variables[name]["scan"], lambda _match, value=replacement: value, text)
    return text.encode("utf-8")


__all__ = ["golden_text_for", "spec_values"]
