"""Neutral wording for what a generated project shows of the catalog (spec 002, D20).

The catalog is written for CELIAN. The owner of an open field is a role of
CELIAN (`OPS`, `SECU`, `FINOPS`, ...) or its author, and a note may cite "the
decision of the DSI" or the author. A generated project has none of them:
nobody there would know who closes the field. The owner and the note are
rewritten when the data goes to Copier. `celian validate` keeps the raw owner,
which it prints to the CELIAN user.

References to documents of CELIAN (ADR, research, gaps) stay: they name no
person (D6).
"""

from __future__ import annotations

import re

TEAM = "l'équipe du projet"
SECURITY = "le relecteur sécurité"
APPLY = "la personne qui lance le premier apply"
COSTS = "la personne qui suit les coûts"

# Every other owner, known or not, is the team.
_OWNERS = {"Lucas": APPLY, "SECU": SECURITY, "FINOPS": COSTS}
_ROLES = "DSI|PO|ARCHI|DATA|DEV|OPS|SECU|FINOPS|QA|BENCH|DOC"
_NAMES = rf"Lucas|{_ROLES}"
_SENTENCE_END = ". "

# Ordered: the long forms go before the bare names they contain.
_DROPPED = (
    # "Décision du DSI du 2026-12-02 (ADR-022, à valider par Lucas) : ..." keeps what follows.
    re.compile(r"[Dd]écision du DSI du [\d-]+ \([^)]*\) ?: ?"),
    re.compile(r" ?\(décision de Lucas du [\d-]+\)"),
    re.compile(r" accordé par Lucas"),
    re.compile(rf"\s*;\s*porteur (?:{_NAMES})(?=[.\s]|$)"),
)
_BRACKET = re.compile(rf"\[({_ROLES})\]")
_NAME = re.compile(rf"\b({_NAMES})\b")


def neutral_owner(owner: str) -> str:
    """The phrase that takes the place of an owner of the catalog."""
    return _OWNERS.get(owner, TEAM)


def neutral_reason(reason: str | None) -> str | None:
    """The note of an open field, without a name of CELIAN."""
    if reason is None:
        return None
    text = reason
    for pattern in _DROPPED:
        text = pattern.sub("", text)
    text = _BRACKET.sub(lambda found: neutral_owner(found.group(1)), text)
    text = _NAME.sub(lambda found: neutral_owner(found.group(1)), text)
    return _sentences_start_upper(text) if text != reason else text


def _sentences_start_upper(text: str) -> str:
    """Capitalise the first letter of the text and of each sentence that a rewrite may have opened."""
    out: list[str] = []
    start = True
    index = 0
    while index < len(text):
        char = text[index]
        out.append(char.upper() if start and char.isalpha() else char)
        if char.isalpha():
            start = False
        elif text.startswith(_SENTENCE_END, index):
            start = True
        index += 1
    return "".join(out)
