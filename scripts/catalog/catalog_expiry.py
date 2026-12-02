"""The expiry list behind --list-expiry (SC-008, ADR-009 section 3; RS-11).

One row per dated field that expires, with the same rules as the check:
verified_on and each source read_on six calendar months after their date,
last_release_on twelve months after. The digest dates of artifacts never
expire and are not listed. No rule is evaluated here: the list says when
each date will fail the check, not whether it fails today.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any

from catalog_findings import json_path
from catalog_rules import RELEASE_MONTHS, VERIFICATION_MONTHS, add_months, target_options

PathParts = tuple[str | int, ...]


@dataclass(frozen=True)
class Expiry:
    """A date, the day it expires, the entry and field it belongs to, and the rule."""

    expires_on: date
    entry: str
    path: str
    rule: str
    dated_on: date

    def render(self) -> str:
        return f"{self.expires_on} {self.entry} {self.path} {self.rule} {self.dated_on}"


def expiry_rows(entries: list[Mapping[str, Any]]) -> list[Expiry]:
    """The rows of every entry, sorted by expiry date, then entry, then path."""
    rows = [row for data in entries for row in _entry_rows(data)]
    return sorted(rows, key=lambda row: (row.expires_on, row.entry, row.path))


def _entry_rows(data: Mapping[str, Any]) -> Iterator[Expiry]:
    for name, target in data["targets"].items():
        for suffix, option in target_options(target):
            yield from _option_rows(data["id"], option, ("targets", name, *suffix))


def _option_rows(entry: str, option: Mapping[str, Any], parts: PathParts) -> Iterator[Expiry]:
    verified = (*parts, "verified_on")
    yield _row(entry, verified, "stale-verification", option["verified_on"], VERIFICATION_MONTHS)
    for index, source in enumerate(option["sources"]):
        where = (*parts, "sources", index, "read_on")
        yield _row(entry, where, "stale-source", source["read_on"], VERIFICATION_MONTHS)
    if "last_release_on" in option:
        where = (*parts, "last_release_on")
        yield _row(entry, where, "release-age", option["last_release_on"], RELEASE_MONTHS)
    for index, companion in enumerate(option.get("companions", [])):
        yield from _option_rows(entry, companion, (*parts, "companions", index))


def _row(entry: str, parts: PathParts, rule: str, value: str, months: int) -> Expiry:
    day = date.fromisoformat(value)
    return Expiry(add_months(day, months), entry, json_path(parts), rule, day)
