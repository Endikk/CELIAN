"""The context and the consequences of an ADR, written by rules (lot 8 of phase 5, web version).

In the plugin, the agent writes the two sections between the marks
`celian:agent` that adr.py leaves empty. The web version has no agent: `draft`
writes them from the data alone, the spec, the questions of the interview and
the catalog (summary of the brick, license or provider, governance, criteria of
choice, coverage by the validation matrix). It invents no fact, no figure and
no version; each sentence below either quotes a field or states what the
blueprint does (the folders `local/` and `gcp/`, `task up`).

`adr_project.write_adrs(request, draft=draft)` keeps a section already written
and fills only an empty one; `celian adr-check` then judges the result like
the text of the agent.
"""

from __future__ import annotations

from collections.abc import Sequence

from celian.adr import (
    AGENT_SECTIONS,
    MODE_KIND,
    MODE_LABEL,
    AdrContext,
    AdrModel,
    _added_bricks,
    _chosen_target_choice,
    _cluster_options,
)
from celian.catalog import Entry, Option
from celian.neutral import neutral_reason

PLACES = {"local": "En local", "gcp": "Sur GCP"}
# What the blueprint does with a target: its folder, and how it starts.
LAYERS = {
    "local": "le dossier `local/` porte cette couche, et `task up` la démarre",
    "gcp": (
        "le dossier `gcp/` porte le code OpenTofu de cette couche, "
        "que l'équipe lance sur son propre projet GCP"
    ),
}
# What a hosting mode leaves to whom (questions.yaml, hosting-operations and R2).
RUN_BY = {
    "managed": "{body} exploite le service.",
    "self-hosted": (
        "L'équipe exploite le composant dans le cluster : sauvegardes, "
        "montées de version et reprise lui reviennent."
    ),
}
NOT_COVERED = "la matrice de validation de CELIAN ne la couvre pas"
NOT_OFFERED = "le catalogue ne la propose pas"
SET_ASIDE = "la raison de la décision l'écarte"
SENTENCE_ENDS = (".", "!", "?")


def draft(model: AdrModel, context: AdrContext) -> dict[str, str]:
    """The text of each section of the agent, from the spec, the questions and the catalog."""
    if model.brick is not None:
        sections = _hosting(model.brick, context)
    elif model.slug == "targets":
        sections = _targets(context)
    else:
        sections = _profile(context)
    return {name: "\n" + "\n".join(lines) + "\n" for name, lines in zip(AGENT_SECTIONS, sections)}


# The three kinds of ADR.


def _targets(context: AdrContext) -> tuple[list[str], list[str]]:
    spec = context.spec
    targets = spec["targets"]
    chosen = _chosen_target_choice(context.question("targets").choices, targets)
    label = chosen.label if chosen is not None else ", ".join(targets)
    name = spec["project"]["name"]
    found = [f"L'entretien fixe les cibles du projet `{name}` : {label}."]
    summary = _summary(context.catalog.get("kubernetes-cluster"), "kubernetes-cluster")
    found.extend(["", *summary] if summary else [])
    consequences = []
    for target, option in _cluster_options(context.catalog):
        if target in targets:
            line = f"{PLACES[target]} : {_named(option)}, {_carried(option)} ; {LAYERS[target]}."
            consequences.append(f"- {line}")
    for target in PLACES:
        if target not in targets:
            consequences.append(
                f"- {PLACES[target]} : aucune couche, le dossier `{target}/` n'est pas généré."
            )
    if "gcp" in targets:
        region = spec["gcp"]["region"]
        consequences.append(f"- La région `{region}` fixe la résidence des données.")
    return found, consequences


def _profile(context: AdrContext) -> tuple[list[str], list[str]]:
    question = context.question("profile")
    profile = context.spec["profile"]
    chosen = question.choice(profile)
    label = chosen.label if chosen is not None else profile
    found = [
        "Le profil règle ce que le cluster local fait tourner en plus du socle commun "
        f"aux profils. Profil retenu à l'entretien : {label}."
    ]
    added = _added_bricks(tuple(one.id for one in question.choices))
    own = added.get(profile, ())
    others = [brick for key, bricks in added.items() if key != profile for brick in bricks]
    consequences: list[str] = []
    if own:
        consequences.extend(["Le cluster local fait tourner en plus ces briques du catalogue :", ""])
        consequences.extend(_brick_lines(context, own))
    missing = [brick for brick in dict.fromkeys(others) if brick not in own]
    if missing:
        if consequences:
            consequences.append("")
        consequences.extend(["Le cluster local ne fait pas tourner ces briques d'un autre profil :", ""])
        consequences.extend(_brick_lines(context, missing))
    return found, consequences or ["Le cluster local fait tourner le socle commun, sans brique de plus."]


def _hosting(brick: str, context: AdrContext) -> tuple[list[str], list[str]]:
    mode = context.spec["hosting"][brick]["mode"]
    entry = context.catalog.get(brick)
    options = entry.gcp if entry is not None else ()
    retained = next((one for one in options if one.kind == MODE_KIND.get(mode)), None)
    found = _summary(entry, brick)
    if found:
        found.append("")
    found.append(_count(options))
    consequences: list[str] = []
    if retained is not None:
        consequences.extend(_retained(retained, mode))
    for option in options:
        if option is not retained:
            consequences.append(f"- L'option {_short(option)} est écartée : {_why_not(option)}.")
            consequences.extend(_criteria(option))
    return found, consequences or [f"- Mode retenu : {MODE_LABEL.get(mode, mode)}."]


# Pieces of text.


def _summary(entry: Entry | None, brick: str) -> list[str]:
    if entry is None or not entry.summary:
        return []
    return [f"Le catalogue de CELIAN décrit la brique `{brick}` ainsi :", "", f"> {entry.summary}"]


def _count(options: Sequence[Option]) -> str:
    if len(options) == 1:
        only = options[0]
        return f"Sur GCP, le catalogue ne connaît qu'une option : {_short(only)}, {_mode(only)}."
    listed = " et ".join(f"{_short(one)} ({_mode(one)})" for one in options)
    return (
        f"Sur GCP, le catalogue connaît {len(options)} options : {listed}. "
        "L'entretien ne peut retenir qu'une option que la matrice de validation "
        "de CELIAN couvre et que le catalogue propose."
    )


def _retained(option: Option, mode: str) -> list[str]:
    run_by = RUN_BY.get(mode, "").format(body=option.facts.governance_body or "Le fournisseur")
    lines = [f"- L'option {_short(option)} est retenue. {run_by}".rstrip()]
    detail = neutral_reason(option.facts.governance_detail)
    if detail:
        lines.append(f"- Gouvernance d'après le catalogue : {_sentence(_lower_first(detail))}")
    lines.extend(_criteria(option))
    return lines


def _criteria(option: Option) -> list[str]:
    criteria = neutral_reason(option.facts.choose_when)
    if not criteria:
        return []
    return [f"- Critère du catalogue pour {_short(option)} : {_sentence(_lower_first(criteria))}"]


def _brick_lines(context: AdrContext, bricks: Sequence[str]) -> list[str]:
    lines = []
    for brick in bricks:
        entry = context.catalog.get(brick)
        option = entry.local if entry is not None else None
        if option is None:
            continue
        role = f" : {_sentence(_lower_first(entry.summary))}" if entry.summary else "."
        lines.append(f"- `{brick}`, {_short(option)}{role}")
    return lines


def _why_not(option: Option) -> str:
    if option.validation != "covered":
        return NOT_COVERED
    if not option.offered:
        return NOT_OFFERED
    return SET_ASIDE


def _named(option: Option) -> str:
    service = option.service or "service sans nom"
    return f"{service} {option.version}" if option.version else service


def _carried(option: Option) -> str:
    facts = option.facts
    kind = f"licence {facts.license}" if facts.license else "service managé"
    return f"{kind}, gouvernance {facts.governance_body}" if facts.governance_body else kind


def _mode(option: Option) -> str:
    return "managé" if option.kind == "managed" else "auto-hébergé dans le cluster"


def _short(option: Option) -> str:
    """The name of the service, before the first comma: the options of the ADR give the rest."""
    return (option.service or "service sans nom").split(",")[0]


def _lower_first(text: str) -> str:
    """A text set after a colon: its first letter lowered, unless it opens an acronym."""
    if len(text) > 1 and text[0].isupper() and text[1].islower():
        return text[0].lower() + text[1:]
    return text


def _sentence(text: str) -> str:
    return text if text.endswith(SENTENCE_ENDS) else f"{text}."
