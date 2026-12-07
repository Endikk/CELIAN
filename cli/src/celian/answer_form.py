"""The form of an answer of the interview, as soon as it is read or typed (spec 004, S39-1).

`--pending` shows the agent every answer of a found answers file (`answered`,
S37-7), before the tech lead confirms anything. So each answer, found in the
file or typed, is held to the field it fills in schema/spec.schema.json: the
subschema of that field alone, its pattern, its length, its number of items.
The rules that tie two fields, such as a name of 4 to 20 characters with the
gcp target, stay at `--out`, which checks the whole spec.

An answer holds no character of a Unicode category that starts with C, "C |
Other | Cc | Cf | Cs | Co | Cn" (<https://www.unicode.org/reports/tr44/>,
table 12, Unicode 18.0.0, read on 2026-12-07): Cc (controls, the line breaks
and the escape of a terminal included), Cf (format characters: the marks of
bidirectional text, the spaces of zero width), and since S40-3 Cs
(surrogates), Co (private use) and Cn (unassigned). PyYAML turns the escape
`\\uD800` of a found file into a lone surrogate, which UTF-8 cannot write:
`--pending` failed on its JSON with a trace. Nor U+2028 LINE SEPARATOR and
U+2029 PARAGRAPH SEPARATOR, which a reader can take for a line break. The
description, a line of 200 characters, is the one field whose pattern lets
them through.

The empty answer, "" or [], is left to `--out`: it leaves its field out, and
`--out` names it missing when the field is required. A refusal names the rule
that failed, never the value, then the rule of the field in words, from the
key `rule` of its question (trial T022, E43-4): "pattern" alone told the
tech lead nothing.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from jsonschema import Draft202012Validator

from celian.questions import Interview, Question
from celian.validate import SchemaUnavailable

# The first letter of the Unicode categories refused: Cc, Cf, Cs, Co and Cn.
FORBIDDEN_CATEGORY = "C"
FORBIDDEN_CHARACTERS = frozenset({"\u2028", "\u2029"})
CHARACTERS = (
    "it holds a character of a Unicode category C (control, format, surrogate, "
    "private use or unassigned), or U+2028 or U+2029"
)


@dataclass(frozen=True)
class AnswerForms:
    """A validator of its field of the spec for each question of kind text or list."""

    fields: Mapping[str, Draft202012Validator]

    def problem(self, question: Question, value: Any) -> str | None:
        """Why VALUE is not an answer to QUESTION, without the value; None when it is one."""
        if question.kind == "choice":
            return None if question.choice(value) is not None else "it is not one of its choices"
        texts = _texts(question, value)
        if texts is None:
            return "a list of texts is expected" if question.kind == "list" else "a text is expected"
        if any(forbidden(text) for text in texts):
            return CHARACTERS
        if value in ("", []):
            return None
        failed = sorted({str(error.validator) for error in self.fields[question.id].iter_errors(value)})
        if failed:
            rule = f": {question.rule}" if question.rule else ""
            return f"it does not fit the field {question.spec_field} of the spec ({', '.join(failed)}){rule}"
        return None


def _texts(question: Question, value: Any) -> list[str] | None:
    if question.kind == "list":
        if isinstance(value, list) and all(isinstance(item, str) for item in value):
            return value
        return None
    return [value] if isinstance(value, str) else None


def forbidden(text: str) -> bool:
    return any(
        unicodedata.category(one).startswith(FORBIDDEN_CATEGORY) or one in FORBIDDEN_CHARACTERS
        for one in text
    )


def load_forms(schema: Mapping[str, Any], interview: Interview) -> AnswerForms:
    """The validators of the fields that the questions of kind text or list fill.

    A field is a subschema of the spec; its `$ref`, such as `#/$defs/line200`,
    resolves against the `$defs` of the spec, copied beside it.
    """
    definitions = schema.get("$defs", {})
    fields: dict[str, Draft202012Validator] = {}
    for question in interview.questions:
        if question.kind == "choice":
            continue
        field = _field(schema, question.spec_field)
        if field is None:
            raise SchemaUnavailable(
                f"the schema has no field {question.spec_field} for the question {question.id}"
            )
        fields[question.id] = Draft202012Validator({"$defs": definitions, **field})
    return AnswerForms(fields)


def _field(schema: Mapping[str, Any], dotted: str) -> Mapping[str, Any] | None:
    node: Any = schema
    for part in dotted.split("."):
        properties = node.get("properties") if isinstance(node, Mapping) else None
        if not isinstance(properties, Mapping) or part not in properties:
            return None
        node = properties[part]
    return node if isinstance(node, Mapping) else None
