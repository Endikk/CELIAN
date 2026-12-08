"""Hosting rules R0 to R4: the mode of each brick on gcp, and its reason (spec 004, T008; FR-006; US-013; RS-05).

The table comes from R3, section 2.3 (specs/004-claude-code-plugin/research/).
For each brick, the first rule that applies wins:

| Rule | Condition | Mode |
| --- | --- | --- |
| R0 | one proposable option, no compliance constraint | that option |
| R0c | one proposable option, managed, compliance constraint | managed |
| R1 | compliance constraint | self-hosted |
| R2 | the team operates no brick | managed |
| R2b | the team operates only stateless bricks, and the brick keeps data | managed |
| R3 | priority to less lock-in | self-hosted |
| R4 | otherwise | managed |

An option is proposable when the catalog marks it covered and offered (a single
managed option without those fields counts as both, catalog.py). A rule only
applies when its mode is proposable, so the mode is always one the validation
matrix covers (principle I). The reasons live in questions.yaml, next to the
questions they answer.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from celian.catalog import Catalog
from celian.questions import Interview

MANAGED = "managed"
SELF_HOSTED = "self-hosted"
MODE_OF_KIND = {"managed": MANAGED, "oss": SELF_HOSTED}


@dataclass(frozen=True)
class HostingAnswers:
    """The answers to the three hosting questions; the defaults when they are not shown."""

    compliance: str = "no"
    operations: str = "none"
    priority: str = "less-operations"


@dataclass(frozen=True)
class HostingChoice:
    brick: str
    mode: str
    rule: str
    reason: str


def proposable_modes(catalog: Catalog, brick: str) -> tuple[str, ...]:
    entry = catalog.get(brick)
    if entry is None:
        return ()
    return tuple(
        MODE_OF_KIND[one.kind]
        for one in entry.gcp
        if one.kind in MODE_OF_KIND and one.validation == "covered" and one.offered
    )


def has_choice(catalog: Catalog, bricks: Iterable[str]) -> bool:
    """Whether a brick has a managed and a self-hosted option, both proposable."""
    return any(len(set(proposable_modes(catalog, brick))) > 1 for brick in bricks)


def choose_all(
    catalog: Catalog, interview: Interview, answers: HostingAnswers
) -> dict[str, HostingChoice | None]:
    """One choice per brick of the spec; None for a brick with no proposable option."""
    hosting = interview.hosting
    return {
        brick: choose(
            brick, proposable_modes(catalog, brick), hosting.stateful[brick], answers, hosting.reasons
        )
        for brick in interview.bricks
    }


def choose(
    brick: str,
    modes: tuple[str, ...],
    stateful: bool,
    answers: HostingAnswers,
    reasons: Mapping[str, str],
) -> HostingChoice | None:
    found = _rule(frozenset(modes), stateful, answers)
    if found is None:
        return None
    rule, mode = found
    return HostingChoice(brick, mode, rule, reasons[rule])


def _rule(modes: frozenset[str], stateful: bool, answers: HostingAnswers) -> tuple[str, str] | None:
    constrained = answers.compliance == "yes"
    if len(modes) == 1:
        (only,) = modes
        if not constrained:
            return "R0", only
        if only == MANAGED:
            return "R0c", MANAGED
    candidates = (
        ("R1", SELF_HOSTED, constrained),
        ("R2", MANAGED, answers.operations == "none"),
        ("R2b", MANAGED, answers.operations == "stateless" and stateful),
        ("R3", SELF_HOSTED, answers.priority == "less-lock-in"),
        ("R4", MANAGED, True),
    )
    for rule, mode, applies in candidates:
        if applies and mode in modes:
            return rule, mode
    return None
