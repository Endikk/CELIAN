"""Readable reasons for what the schema refuses (spec 002, T026; FR-004, FR-005).

python-jsonschema words some refusals badly: a forbidden key written as
`{"not": {}}` reads "should not be valid under {}" (E3-4). The rule name stays
the keyword of the schema; only the reason changes.
"""

from __future__ import annotations

from typing import Any

from jsonschema.exceptions import ValidationError

MAX_REASON = 300

FORBIDDEN_WITHOUT = {
    ("profile",): "profile is not allowed without the local target",
    ("gcp",): "gcp is not allowed without the gcp target",
    ("hosting",): "hosting is not allowed without the gcp target",
    ("load",): "load is not allowed without the gcp target",
}


def reason_of(failure: ValidationError) -> str:
    path = tuple(failure.absolute_path)
    text = _special(failure, path) or failure.message
    one_line = " ".join(text.split())
    if len(one_line) > MAX_REASON:
        return one_line[: MAX_REASON - 3] + "..."
    return one_line


def _special(failure: ValidationError, path: tuple[Any, ...]) -> str | None:
    if failure.validator == "const" and path == ("schema_version",):
        return (
            f"schema_version {failure.instance!r} is unknown: "
            f"this CLI reads version {failure.validator_value!r}"
        )
    if failure.validator == "enum" and path[:1] == ("targets",):
        covered = ", ".join(str(value) for value in failure.validator_value)
        return (
            f"{failure.instance!r} is outside the MVP matrix: "
            f"only the targets {covered} are covered"
        )
    if failure.validator == "not":
        return _forbidden(failure, path)
    return None


def _forbidden(failure: ValidationError, path: tuple[Any, ...]) -> str | None:
    if failure.validator_value == {}:
        return FORBIDDEN_WITHOUT.get(path)
    if isinstance(failure.validator_value, dict) and "pattern" in failure.validator_value:
        pattern = failure.validator_value["pattern"]
        return f"{path[-1]} must not match the restricted pattern {pattern!r}"
    return None
