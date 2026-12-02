"""Does a `pattern` ending in `$` accept a string that ends with a newline? (T015, RS-06)

In Python, `$` also matches just before a final newline, while a JSON Schema
pattern follows ECMA 262. python-jsonschema evaluates `pattern` with re.search.
The test records what the pinned version does, and keeps guarding it: if an
upgrade changes the answer, the test fails and the CLI rule that refuses a
trailing newline is reviewed (ADR-009, "Negatives").
"""

from __future__ import annotations

import pytest
from jsonschema import Draft202012Validator

DOLLAR = {"type": "string", "pattern": "^[a-z]+$"}
LOOKAHEAD = {"type": "string", "pattern": "^[a-z]+(?![\\s\\S])"}


def _accepts(schema: dict[str, object], value: str) -> bool:
    return Draft202012Validator(schema).is_valid(value)


def test_a_dollar_pattern_accepts_a_trailing_newline() -> None:
    assert _accepts(DOLLAR, "abc\n") is True


def test_a_dollar_pattern_still_refuses_other_whitespace() -> None:
    assert _accepts(DOLLAR, "abc ") is False
    assert _accepts(DOLLAR, "abc\n\n") is False


def test_a_dollar_pattern_accepts_the_clean_string() -> None:
    assert _accepts(DOLLAR, "abc") is True


@pytest.mark.parametrize("value", ["abc\n", "abc\r\n", "abc\n\n"])
def test_a_lookahead_pattern_refuses_every_trailing_newline(value: str) -> None:
    assert _accepts(LOOKAHEAD, value) is False


def test_a_lookahead_pattern_accepts_the_clean_string() -> None:
    assert _accepts(LOOKAHEAD, "abc") is True
