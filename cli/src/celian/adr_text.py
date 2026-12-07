"""Read a project ADR: its YAML header, the text of the agent, and how it differs from its render (spec 004, T010; RS-06).

The text of the agent stands between two marked lines, one pair per section:

    <!-- celian:agent context -->
    ...
    <!-- celian:agent end -->

`split_agent` empties each pair and returns what stood inside; `fill` puts that
text back into a new render. Everything outside the pairs must then equal the
render of the spec and the catalog, byte for byte (R3, section 4, D4).
`compare` says where a file differs, one finding per section, with the rule
that names the gap.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from celian.adr import AGENT_SECTIONS, END, AdrContext, AdrModel, render
from celian.findings import Finding, error
from celian.strict_yaml import load_text

HEADER_OPEN = "---\n"
HEADER_CLOSE = "\n---\n"
HEADER_KEY = "spec_fields"
POINTER = re.compile(r"^(/[a-z][a-z0-9_]*)+$")
MARKED = re.compile(r"^<!-- celian:agent ([a-z]+) -->$")
SHOWN = 160
AGENT_NAMES = {"context": "le contexte", "consequences": "les conséquences"}
# The rule of a section that differs from its render.
SECTION_RULES = {
    "Options considérées": "adr-facts",
    "Sources": "adr-facts",
    "Contexte": "adr-layout",
    "Conséquences": "adr-layout",
}


class MarkersBroken(Exception):
    """The marked lines of the agent are missing, doubled or not closed."""


@dataclass(frozen=True)
class Header:
    fields: tuple[str, ...] = ()
    problem: str | None = None


def read_header(text: str, shown: str) -> Header:
    """The `spec_fields` of the YAML header, read with the strict loader of the spec."""
    if not text.startswith(HEADER_OPEN):
        return Header(problem="the file must open with a YAML header between two --- lines")
    end = text.find(HEADER_CLOSE, len(HEADER_OPEN) - 1)
    if end < 0:
        return Header(problem="the YAML header has no closing --- line")
    loaded = load_text(text[len(HEADER_OPEN) : end + 1], shown)
    if loaded.findings:
        first = loaded.findings[0]
        return Header(problem=f"the YAML header cannot be read: [{first.rule}] {first.message}")
    data = loaded.data
    if not isinstance(data, Mapping) or set(data) != {HEADER_KEY}:
        return Header(problem=f"the YAML header must hold {HEADER_KEY} and nothing else")
    fields = data[HEADER_KEY]
    if not isinstance(fields, list) or not fields:
        return Header(problem=f"{HEADER_KEY} must list at least one field of the spec")
    if not all(isinstance(one, str) and POINTER.match(one) for one in fields):
        return Header(problem=f"{HEADER_KEY} must list JSON pointers such as /targets")
    if len(set(fields)) != len(fields):
        return Header(problem=f"{HEADER_KEY} names a field twice")
    return Header(tuple(fields))


def split_agent(text: str) -> tuple[str, dict[str, str]]:
    """The text with each marked section emptied, and what the agent wrote in each."""
    kept: list[str] = []
    blocks: dict[str, str] = {}
    current: str | None = None
    inside: list[str] = []
    for line in text.split("\n"):
        section = _marked(line)
        if current is None:
            if section == "end":
                raise MarkersBroken("an end line comes before its opening line")
            if section is not None:
                if section in blocks:
                    raise MarkersBroken(f"the section {section} is marked twice")
                current, inside = section, []
            kept.append(line)
        elif section == "end":
            blocks[current] = "\n".join(inside)
            kept.extend(["", line])
            current = None
        elif section is not None:
            raise MarkersBroken(f"the section {current} is not closed before the next marked line")
        else:
            inside.append(line)
    if current is not None:
        raise MarkersBroken(f"the section {current} is not closed")
    missing = [one for one in AGENT_SECTIONS if one not in blocks]
    if missing:
        raise MarkersBroken(f"no marked lines for {', '.join(missing)}")
    return "\n".join(kept), blocks


def _marked(line: str) -> str | None:
    found = MARKED.match(line)
    if found is None:
        return None
    name = found.group(1)
    if name != "end" and name not in AGENT_SECTIONS:
        raise MarkersBroken(f"unknown marked section {name!r}")
    return name


def fill(rendered: str, blocks: Mapping[str, str]) -> str:
    """A render with the text of the agent put back between its marked lines."""
    out: list[str] = []
    skipping = False
    for line in rendered.split("\n"):
        section = _marked(line)
        if skipping:
            if section == "end":
                out.append(line)
                skipping = False
            continue
        out.append(line)
        if section is not None and section != "end" and section in blocks:
            out.extend(blocks[section].split("\n"))
            skipping = True
    return "\n".join(out)


def compare(model: AdrModel, text: str, context: AdrContext, shown: str) -> list[Finding]:
    """The gaps between an ADR and the render of its model, one finding per section."""
    where = model.fields[0]
    try:
        stripped, blocks = split_agent(text)
    except MarkersBroken as exc:
        message = f"{exc}; each section of the agent opens with its marked line, then {END}"
        return [error(shown, where, "adr-markers", message)]
    expected = render(model, context)
    found = [] if stripped == expected else _differences(model, stripped, expected, context, shown)
    for section in AGENT_SECTIONS:
        if not blocks[section].strip():
            message = f"{AGENT_NAMES[section]} is not written yet: write it between its marks"
            found.append(error(shown, where, "adr-text", message))
    return found


def _differences(
    model: AdrModel, actual: str, expected: str, context: AdrContext, shown: str
) -> list[Finding]:
    where = model.fields[0]
    have, want = _sections(actual), _sections(expected)
    if [name for name, _ in have] != [name for name, _ in want]:
        order = ", ".join(name for name, _ in want if name)
        message = f"the sections must be, in this order: {order}; write between the marks"
        return [error(shown, where, "adr-layout", message)]
    found: list[Finding] = []
    for (name, lines), (_, wanted) in zip(have, want, strict=True):
        if lines == wanted:
            continue
        rule = _rule(model, name, lines, context)
        found.append(error(shown, where, rule, _message(model, name, rule, lines, wanted)))
    return found


def _sections(text: str) -> list[tuple[str, list[str]]]:
    """The part before the first `## ` heading, then each `## ` section, with its lines."""
    sections: list[tuple[str, list[str]]] = [("", [])]
    for line in text.split("\n"):
        if line.startswith("## "):
            sections.append((line[3:], []))
        sections[-1][1].append(line)
    return sections


def _rule(model: AdrModel, name: str, lines: Sequence[str], context: AdrContext) -> str:
    if name == "Décision":
        if model.brick is not None and _reason_line(model, context) not in lines:
            return "adr-reason"
        return "adr-decision"
    return SECTION_RULES.get(name, "adr-facts")


def _reason_line(model: AdrModel, context: AdrContext) -> str:
    return f"> {context.spec['hosting'][model.brick]['reason']}"


def _message(
    model: AdrModel, name: str, rule: str, lines: Sequence[str], wanted: Sequence[str]
) -> str:
    if rule == "adr-reason":
        return f"the decision must repeat {model.fields[0]}/reason of the spec word for word"
    if rule == "adr-layout":
        return f"{name}: write only between the marked lines"
    part = f"the section {name}" if name else "the header, the title or the table at the top"
    return f"{part} differs from the spec and the catalog; expected: {_first_gap(lines, wanted)}"


def _first_gap(lines: Sequence[str], wanted: Sequence[str]) -> str:
    for have, want in zip(lines, wanted, strict=False):
        if have != want:
            return _shown(want)
    if len(wanted) > len(lines):
        return _shown(wanted[len(lines)])
    return f"no line after {_shown(wanted[-1])}" if wanted else "nothing"


def _shown(line: str) -> str:
    text = line if len(line) <= SHOWN else line[: SHOWN - 3] + "..."
    return repr(text)
