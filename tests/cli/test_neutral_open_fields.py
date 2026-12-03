"""The open fields that a generated project shows name no one of CELIAN (spec 002, D20, E12-15).

The catalog is written for CELIAN: its owners are `OPS`, `SECU`, `FINOPS`,
`Lucas`, and its notes cite "Décision du DSI ... à valider par Lucas". A
generated project has none of them, so nobody there would know who closes the
field (SECU review of 2026-12-03). `celian.neutral` rewrites the owner and the
note when the data goes to Copier; `celian validate` keeps the raw owner, which
it prints to the CELIAN user.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from celian.catalog import load_catalog
from celian.copier_run import copier_data
from celian.neutral import neutral_owner, neutral_reason
from celian.resolve import resolve
from celian.strict_yaml import load_spec
from celian_catalog_testing import REAL_CATALOG

REPO = Path(__file__).resolve().parents[2]
EXAMPLES = REPO / "schema" / "examples" / "valid"
ROLES = "DSI|PO|ARCHI|DATA|DEV|OPS|SECU|FINOPS|QA|BENCH|DOC"
INTERNAL = re.compile(rf"Lucas|\[(?:{ROLES})\]|\b(?:{ROLES})\b|[Dd]écision du DSI")
TEAM = "l'équipe du projet"
SECURITY = "le relecteur sécurité"
APPLY = "la personne qui lance le premier apply"
COSTS = "la personne qui suit les coûts"
NEUTRAL_OWNERS = {TEAM, SECURITY, APPLY, COSTS}


@pytest.mark.parametrize(
    ("owner", "expected"),
    [
        ("OPS", TEAM),
        ("DEV", TEAM),
        ("ARCHI", TEAM),
        ("DSI", TEAM),
        ("SECU", SECURITY),
        ("FINOPS", COSTS),
        ("Lucas", APPLY),
        ("someone-else", TEAM),
    ],
)
def test_an_owner_becomes_a_neutral_phrase(owner: str, expected: str) -> None:
    assert neutral_owner(owner) == expected


def test_the_decision_of_the_dsi_sentence_loses_its_source_and_keeps_its_content() -> None:
    raw = (
        "Décision du DSI du 2026-12-02 (ADR-022, à valider par Lucas) : zot tourne en root "
        "si l'essai non root échoue ; OPS essaie, SECU tranche. Repris dans le README généré."
    )
    got = neutral_reason(raw)
    assert got is not None
    assert not INTERNAL.search(got), got
    assert got.startswith("Zot tourne en root si l'essai non root échoue")
    assert f"{TEAM} essaie, {SECURITY} tranche" in got


def test_a_trailing_owner_clause_is_dropped() -> None:
    raw = "Racine de Keycloak inscriptible, un intrus dans le pod peut y écrire ; porteur OPS. Repris dans le README généré."
    assert neutral_reason(raw) == "Racine de Keycloak inscriptible, un intrus dans le pod peut y écrire. Repris dans le README généré."


def test_the_name_of_lucas_after_a_decision_or_an_apply_is_dropped() -> None:
    assert neutral_reason("Livre Flux sans source (décision de Lucas du 2026-11-21) ; la source reste à choisir.") == (
        "Livre Flux sans source ; la source reste à choisir."
    )
    assert neutral_reason("Se lit au premier apply accordé par Lucas.") == "Se lit au premier apply."


def test_a_role_name_inside_a_note_becomes_its_phrase() -> None:
    assert neutral_reason("Question de coût ; FINOPS la chiffre.") == f"Question de coût ; {COSTS} la chiffre."
    assert neutral_reason("OPS confirme.") == f"{TEAM[0].upper()}{TEAM[1:]} confirme."


def test_a_note_without_name_is_unchanged_and_none_stays_none() -> None:
    text = "Le condensat de 1.34.0 reste valide ; la mise à jour passe par Renovate."
    assert neutral_reason(text) == text
    assert neutral_reason(None) is None


def test_the_references_to_documents_of_celian_stay() -> None:
    """D6: an ADR or a research number names no person."""
    assert "ADR-010" in (neutral_reason("L'ADR-010 reste à confirmer par OPS.") or "")


def test_no_owner_and_no_note_of_the_real_catalog_names_celian_after_the_rewrite() -> None:
    catalog = load_catalog(REAL_CATALOG)
    seen = 0
    for entry in catalog.entries.values():
        options = [*entry.gcp, *([entry.local] if entry.local else [])]
        for option in options:
            for item in [*option.pending, *(p for one in option.companions for p in one.pending)]:
                seen += 1
                assert neutral_owner(item.owner) in NEUTRAL_OWNERS
                reason = neutral_reason(item.reason)
                assert reason is None or not INTERNAL.search(reason), f"{entry.id} {item.topic}: {reason}"
    assert seen > 30


@pytest.mark.parametrize("name", ["golden.yaml", "gcp-only.yaml", "local-standard.yaml", "local-lite.yaml"])
def test_the_data_for_copier_holds_neutral_open_fields(name: str) -> None:
    spec = load_spec(EXAMPLES / name, name).data
    resolution = resolve(spec, load_catalog(REAL_CATALOG), name)
    data = copier_data(spec, resolution)

    assert data["open_fields"], "the example must leave fields open for this test to mean something"
    for one in data["open_fields"]:
        assert one["owner"] in NEUTRAL_OWNERS, one
        assert one["reason"] is None or not INTERNAL.search(one["reason"]), one


def test_validate_keeps_the_raw_owner_for_the_celian_user() -> None:
    spec = load_spec(EXAMPLES / "golden.yaml", "golden").data
    resolution = resolve(spec, load_catalog(REAL_CATALOG), "golden")
    assert any(one.owner in {"OPS", "SECU", "FINOPS", "Lucas", "DEV"} for one in resolution.open_fields)
    assert any(" owner OPS" in one.render() for one in resolution.open_fields)
