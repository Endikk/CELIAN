"""The answers to the requests outside the MVP (spec 004, T007; FR-008; US-002; R3, section 5).

`apps/plugin/data/out-of-scope.yaml` holds what CELIAN says when a request falls
outside the MVP, and what it offers instead. The model spots the request; it
does not write the answer. Each row of section 6 of the PRD
(`docs/prd-mvp.md`, "Non-objectifs du MVP") has exactly one answer, named by
`prd_row`, the text of its first cell. Other answers (a secret, an apply, the
licence) name their source instead.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
PRD = REPO / "docs" / "prd-mvp.md"
OUT_OF_SCOPE = REPO / "apps" / "plugin" / "data" / "out-of-scope.yaml"
SECTION = "## 6. Non-objectifs du MVP"
ID = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
ENTRY_KEYS = {"id", "prd_row", "source", "topics", "answer", "offer"}
REQUIRED_KEYS = {"id", "source", "topics", "answer", "offer"}
# The requests US-002 names (PRD, section 4), as they may be said.
US002_TOPICS = ("AWS", "Azure", "on-prem", "cloud souverain", "data", "IoT", "mobile")


def _prd_rows() -> list[str]:
    lines = PRD.read_text(encoding="utf-8").splitlines()
    start = lines.index(SECTION)
    rows: list[str] = []
    for line in lines[start + 1 :]:
        if line.startswith("## "):
            break
        if line.startswith("|"):
            rows.append(line.strip("|").split("|")[0].strip())
    header, separator, *body = rows
    assert header == "Hors MVP" and set(separator) <= {"-", " "}
    return body


def _requests() -> list[dict[str, Any]]:
    data = yaml.safe_load(OUT_OF_SCOPE.read_text(encoding="utf-8"))
    assert sorted(data) == ["requests", "source", "version"]
    assert data["version"] == 1
    requests: list[dict[str, Any]] = data["requests"]
    return requests


def test_the_section_of_the_prd_is_found() -> None:
    rows = _prd_rows()

    assert "AWS et Azure" in rows
    assert len(rows) >= 10


def test_each_row_of_the_prd_has_exactly_one_answer() -> None:
    named = Counter(entry["prd_row"] for entry in _requests() if "prd_row" in entry)

    assert sorted(named) == sorted(_prd_rows())
    assert all(count == 1 for count in named.values()), named


def test_each_answer_says_it_and_offers_what_is_available() -> None:
    requests = _requests()

    assert len(requests) >= len(_prd_rows())
    for entry in requests:
        assert REQUIRED_KEYS <= set(entry) <= ENTRY_KEYS, entry.get("id")
        assert ID.match(entry["id"])
        for field in ("source", "answer", "offer"):
            value = entry[field]
            assert isinstance(value, str) and value and value.strip() == value, entry["id"]
            assert "\n" not in value, entry["id"]
        assert entry["topics"] and all(isinstance(topic, str) for topic in entry["topics"])


def test_the_ids_are_unique() -> None:
    ids = [entry["id"] for entry in _requests()]

    assert len(ids) == len(set(ids))


def test_the_requests_named_by_us002_have_an_answer() -> None:
    topics = [topic.lower() for entry in _requests() for topic in entry["topics"]]

    missing = [name for name in US002_TOPICS if not any(name.lower() in t for t in topics)]

    assert not missing, missing


@pytest.mark.parametrize("request_id", ["license", "language"])
def test_the_licence_and_the_language_are_answered_as_outside_the_mvp(request_id: str) -> None:
    by_id = {entry["id"]: entry for entry in _requests()}

    assert "2026-12-05" in by_id[request_id]["source"]
