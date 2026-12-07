"""The ADR of a generated project: which ones a spec needs, and their text (spec 004, T010; FR-013; RS-06).

One ADR per field that changes the architecture (R3 of spec 004, section 3.1,
decision D3):

| ADR | Fields | When |
| --- | --- | --- |
| ADR-001-targets.md | /targets, and /gcp/region with gcp | always |
| ADR-002-local-profile.md | /profile | with local |
| ADR-003 to ADR-006, <brick>-hosting.md | /hosting/<brick> | with gcp |

The number is fixed by field: a new render renumbers nothing, and a gap
(no ADR-002 for GCP alone) is wanted.

`render` writes all that comes from the spec, the questions of the interview
and the catalog: the YAML header `spec_fields`, the title, the options with
their facts, the decision with the answer or the reason word for word, and the
sources. The agent of the plugin writes the context and the consequences
between two marked lines, which `render` leaves empty; adr_text.py splits a
file into its factual part and the text of the agent.

The text is French, like the documents of the generated project. It names no
person and no role: the free texts of the catalog go through neutral.py.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from celian.catalog import Catalog, CatalogStamp, Option
from celian.git_context import CELIAN_URL
from celian.neutral import neutral_reason
from celian.questions import Choice, Interview, Question
from celian.resolve import deduced_bricks

ADR_FOLDER = ("docs", "adr")
AGENT_SECTIONS = ("context", "consequences")
BEGIN = "<!-- celian:agent {section} -->"
END = "<!-- celian:agent end -->"
CELIAN_WEB = CELIAN_URL.removesuffix(".git")
SPEC_FILE = "celian.spec.yaml"
# The questions whose labels and effects the ADR quote.
QUOTED_QUESTIONS = ("targets", "profile", "gcp-region")

# The bricks with a hosting mode, their number and how a title names them,
# after "Hébergement": "de" and the article, contracted where French contracts
# it (du, des; trial T022, E43-3).
HOSTING = {
    "database": (3, "de la base de données"),
    "cache": (4, "du cache"),
    "gateway": (5, "de la passerelle d'entrée (Gateway API)"),
    "secrets": (6, "des secrets"),
}
MODE_KIND = {"managed": "managed", "self-hosted": "oss"}
MODE_LABEL = {"managed": "managé", "self-hosted": "auto-hébergé dans le cluster"}
WHERE = {"local": "sur le PC", "gcp": "sur GCP"}
NOTE = (
    "Les faits de cet ADR viennent de la spec, de l'entretien et du catalogue de CELIAN ; "
    "`celian adr-check` vérifie qu'ils n'ont pas changé. Le texte placé entre les marques "
    "`celian:agent` est libre."
)
EFFECT = "Ce que la réponse change, d'après l'entretien :"
REGION_EFFECT = "Ce que la région change, d'après l'entretien :"
CHOICES = "Les réponses possibles de l'entretien."


@dataclass(frozen=True)
class AdrModel:
    number: int
    slug: str
    fields: tuple[str, ...]
    brick: str | None = None

    @property
    def label(self) -> str:
        return f"ADR-{self.number:03d}"

    @property
    def name(self) -> str:
        return f"{self.label}-{self.slug}.md"


@dataclass(frozen=True)
class AdrContext:
    """What a render reads: the valid spec, the catalog, the questions, the lock."""

    spec: Mapping[str, Any]
    catalog: Catalog
    interview: Interview
    stamp: CatalogStamp
    blueprint_sha: str

    def question(self, question_id: str) -> Question:
        found = self.interview.get(question_id)
        if found is None:
            raise KeyError(f"the questions have no {question_id!r}")
        return found


Parts = tuple[str, list[str], list[str], list[str]]


def expected_models(spec: Mapping[str, Any]) -> tuple[AdrModel, ...]:
    """The ADR that a valid spec needs, in the order of their numbers."""
    targets = spec["targets"]
    fields = ("/targets", "/gcp/region") if "gcp" in targets else ("/targets",)
    models = [AdrModel(1, "targets", fields)]
    if "profile" in spec:
        models.append(AdrModel(2, "local-profile", ("/profile",)))
    hosting = spec.get("hosting") or {}
    for brick, (number, _) in HOSTING.items():
        if brick in hosting:
            models.append(AdrModel(number, f"{brick}-hosting", (f"/hosting/{brick}",), brick))
    return tuple(models)


def all_model_names() -> frozenset[str]:
    """The name of every ADR a spec may need, whatever its targets."""
    full = {"targets": ["local", "gcp"], "profile": "standard", "hosting": dict.fromkeys(HOSTING)}
    return frozenset(model.name for model in expected_models(full))


def begin_line(section: str) -> str:
    return BEGIN.format(section=section)


def render(model: AdrModel, context: AdrContext) -> str:
    """The whole ADR, with the two sections of the agent left empty."""
    if model.brick is not None:
        title, options, decision, sources = _hosting(model.brick, context)
    elif model.slug == "targets":
        title, options, decision, sources = _targets(context)
    else:
        title, options, decision, sources = _profile(context)
    lines = [
        "---",
        "spec_fields:",
        *(f"  - {field}" for field in model.fields),
        "---",
        "",
        f"# {model.label}. {title}",
        "",
        *_meta(model, context),
        "",
        NOTE,
        "",
        *_section("Contexte", _agent_block("context")),
        *_section("Options considérées", options),
        *_section("Décision", decision),
        *_section("Conséquences", _agent_block("consequences")),
        *_section("Sources", sources),
        f"Les ADR et les benchmarks de CELIAN cités sont dans "
        f"<{CELIAN_WEB}/tree/{context.blueprint_sha}/docs>, au commit du blueprint.",
    ]
    return "\n".join(lines) + "\n"


def _meta(model: AdrModel, context: AdrContext) -> list[str]:
    fields = ", ".join(f"`{field}`" for field in model.fields)
    stamp = context.stamp
    verified = stamp.verified_on or "non datée"
    catalog = f"empreinte SHA-256 `{stamp.sha256}`, dernière vérification le {verified}"
    rows = [
        ("Statut", "accepté"),
        ("Champs de la spec", f"{fields} de `{SPEC_FILE}`"),
        ("Catalogue de CELIAN", catalog),
    ]
    return _table(("Champ", "Valeur"), rows)


def _section(heading: str, body: Sequence[str]) -> list[str]:
    return [f"## {heading}", "", *body, ""]


def _agent_block(section: str) -> list[str]:
    return [begin_line(section), "", END]


def _quote(intro: str, text: str) -> list[str]:
    return [intro, "", f"> {text}"]


# The three kinds of ADR.


def _targets(context: AdrContext) -> Parts:
    spec = context.spec
    question = context.question("targets")
    chosen = _chosen_target_choice(question.choices, spec["targets"])
    rows = [
        (one.label, _codes(one.value), _kept(one is chosen)) for one in question.choices
    ]
    clusters = _cluster_options(context.catalog)
    options = [CHOICES, "", *_table(("Option", "Cibles", "Verdict"), rows), ""]
    options.append("Cluster Kubernetes de chaque cible, d'après le catalogue de CELIAN.")
    for target, option in clusters:
        heading = f"### {option.service}, {WHERE[target]}"
        options.extend(["", heading, "", *_facts(option, target)])
    label = chosen.label if chosen is not None else "autre réponse"
    decision = [f"Cibles retenues : {label} ({_codes(spec['targets'])}).", ""]
    decision.extend(_quote(EFFECT, question.effect))
    if "gcp" in spec["targets"]:
        decision.extend(["", f"Région GCP retenue : `{spec['gcp']['region']}`.", ""])
        decision.extend(_quote(REGION_EFFECT, context.question("gcp-region").effect))
    groups = ((f"{option.service}, {WHERE[target]}", option) for target, option in clusters)
    return "Cibles du projet", options, decision, _sources(groups)


def _chosen_target_choice(choices: Iterable[Choice], targets: Sequence[str]) -> Choice | None:
    return next((one for one in choices if set(_values(one.value)) == set(targets)), None)


def _cluster_options(catalog: Catalog) -> list[tuple[str, Option]]:
    entry = catalog.get("kubernetes-cluster")
    if entry is None:
        return []
    found: list[tuple[str, Option]] = []
    if entry.local is not None:
        found.append(("local", entry.local))
    found.extend(("gcp", option) for option in entry.gcp)
    return found


def _profile(context: AdrContext) -> Parts:
    question = context.question("profile")
    profile = context.spec["profile"]
    added = _added_bricks(tuple(one.id for one in question.choices))
    rows = [
        (one.label, f"`{one.id}`", _codes(added[one.id]) or "aucune", _kept(one.id == profile))
        for one in question.choices
    ]
    shown = _local_options(context.catalog, _union(added.values()))
    header = ("Option", "Profil", "Briques ajoutées sur le PC", "Verdict")
    options = [CHOICES, "", *_table(header, rows), ""]
    options.append("Briques qu'un profil ajoute sur le PC, d'après le catalogue de CELIAN.")
    for brick, option in shown:
        options.extend(["", f"### {brick} : {option.service}", "", *_facts(option, "local")])
    chosen = question.choice(profile)
    label = chosen.label if chosen is not None else profile
    decision = [f"Profil retenu : {label} (`{profile}`).", ""]
    decision.extend(_quote(EFFECT, question.effect))
    groups = ((f"{brick} : {option.service}", option) for brick, option in shown)
    return "Profil de l'environnement local", options, decision, _sources(groups)


def _added_bricks(profiles: Sequence[str]) -> dict[str, tuple[str, ...]]:
    """For each profile, the bricks it runs on the PC that another profile does not."""
    bricks = {profile: deduced_bricks("local", profile) for profile in profiles}
    common = set.intersection(*(set(one) for one in bricks.values())) if bricks else set()
    return {
        profile: tuple(one for one in found if one not in common)
        for profile, found in bricks.items()
    }


def _union(groups: Iterable[Sequence[str]]) -> tuple[str, ...]:
    seen: list[str] = []
    for group in groups:
        seen.extend(one for one in group if one not in seen)
    return tuple(seen)


def _local_options(catalog: Catalog, bricks: Sequence[str]) -> list[tuple[str, Option]]:
    found: list[tuple[str, Option]] = []
    for brick in bricks:
        entry = catalog.get(brick)
        if entry is not None and entry.local is not None:
            found.append((brick, entry.local))
    return found


def _hosting(brick: str, context: AdrContext) -> Parts:
    chosen = context.spec["hosting"][brick]
    mode, reason = chosen["mode"], chosen["reason"]
    entry = context.catalog.get(brick)
    choices = entry.gcp if entry is not None else ()
    retained = next((one for one in choices if one.kind == MODE_KIND.get(mode)), None)
    options = [f"Options du catalogue de CELIAN pour la brique `{brick}` sur GCP."]
    for option in choices:
        verdict = _verdict(option, option is retained)
        options.extend(["", f"### {option.service}", "", *_facts(option, "gcp", verdict)])
    service = retained.service if retained is not None else "aucune option du catalogue"
    mode_label = MODE_LABEL.get(mode, mode)
    decision = [f"Mode retenu sur GCP : {mode_label} (`{mode}`), avec {service}.", ""]
    intro = f"Raison donnée à l'entretien, reprise de `/hosting/{brick}/reason` :"
    decision.extend(_quote(intro, reason))
    groups = ((option.service or brick, option) for option in choices)
    return f"Hébergement {HOSTING[brick][1]} sur GCP", options, decision, _sources(groups)


def _kept(chosen: bool) -> str:
    return "retenue" if chosen else "écartée"


def _verdict(option: Option, retained: bool) -> str:
    if retained:
        return "retenue"
    if option.validation != "covered":
        return "écartée : la matrice de validation de CELIAN ne la couvre pas"
    if not option.offered:
        return "écartée : le catalogue ne la propose pas"
    return "écartée par la raison de la décision"


# Facts and sources of an option.


def _facts(option: Option, target: str, verdict: str | None = None) -> list[str]:
    facts = option.facts
    governance = None
    if facts.governance_model:
        governance = f"`{facts.governance_model}`, {facts.governance_body}"
    optional = (
        ("Licence", facts.license),
        ("Fournisseur", facts.provider),
        ("Gouvernance", governance),
        ("Détail de la gouvernance", neutral_reason(facts.governance_detail)),
        ("Version", option.version),
        ("Statut", option.status),
        ("Vérifié le", option.verified_on),
        ("Matrice de validation de CELIAN", _matrix(option) if target == "gcp" else None),
        ("À choisir quand", neutral_reason(facts.choose_when)),
        ("ADR de CELIAN", ", ".join(facts.adr)),
        ("Verdict", verdict),
    )
    rows = [("Mode", _mode(option, target))]
    rows.extend((name, value) for name, value in optional if value)
    return _table(("Fait", "Valeur"), rows)


def _mode(option: Option, target: str) -> str:
    if option.kind == "managed":
        return "managé (`managed`)"
    if option.kind == "absent":
        return "aucun service (`absent`)"
    if target == "gcp":
        return "auto-hébergé dans le cluster (`self-hosted`)"
    return "libre, dans le cluster du PC (`oss`)"


def _matrix(option: Option) -> str:
    if option.validation != "covered":
        return "non couverte, donc non proposée par l'entretien"
    if not option.offered:
        return "couverte, non proposée par l'entretien"
    return "couverte, proposée par l'entretien"


def _sources(groups: Iterable[tuple[str, Option]]) -> list[str]:
    lines: list[str] = []
    for title, option in groups:
        if not option.facts.sources:
            continue
        if lines:
            lines.append("")
        lines.extend([f"{title} :", ""])
        for source in option.facts.sources:
            line = f"- <{source.url}>, lue le {source.read_on}."
            establishes = neutral_reason(source.establishes)
            lines.append(f"{line} {_flat(establishes)}" if establishes else line)
    return lines


# Markdown.


def _table(header: Sequence[str], rows: Iterable[Sequence[str]]) -> list[str]:
    lines = [_row(header), _row(["---"] * len(header))]
    lines.extend(_row(row) for row in rows)
    return lines


def _row(cells: Sequence[str]) -> str:
    return "| " + " | ".join(_cell(cell) for cell in cells) + " |"


def _cell(text: str) -> str:
    """One table cell: a pipe is escaped so that it does not end the cell."""
    return "\\|".join(_flat(text).split("|"))


def _flat(text: str) -> str:
    return " ".join(str(text).split())


def _codes(values: Any) -> str:
    return ", ".join(f"`{one}`" for one in _values(values))


def _values(value: Any) -> tuple[str, ...]:
    if isinstance(value, str):
        return (value,)
    return tuple(value)
