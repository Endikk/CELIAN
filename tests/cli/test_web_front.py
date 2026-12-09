"""The files of the web page, apps/web/ (lot 8).

The page works offline and loads nothing from elsewhere: no file names an
address in http:// or https:// outside a comment. Nothing from the server
becomes HTML: no innerHTML, outerHTML, insertAdjacentHTML nor document.write.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WEB = REPO / "apps" / "web"
# Comments removed before the search, by extension. A `//` comment counts only
# on a line of its own: one that follows code could hide an address of a string.
COMMENTS = {
    ".js": (re.compile(r"/\*.*?\*/", re.DOTALL), re.compile(r"^\s*//.*$", re.MULTILINE)),
    ".css": (re.compile(r"/\*.*?\*/", re.DOTALL),),
    ".html": (re.compile(r"<!--.*?-->", re.DOTALL),),
    ".yaml": (re.compile(r"^\s*#.*$", re.MULTILINE),),
    ".md": (),
}
ADDRESS = re.compile(r"https?://", re.IGNORECASE)
HTML_SINKS = ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write")


def _files() -> list[Path]:
    return sorted(path for path in WEB.rglob("*") if path.is_file())


def test_the_page_holds_only_known_kinds_of_files() -> None:
    names = {path.name for path in _files()}

    assert {"index.html", "app.js", "style.css", "README.md"} <= names
    assert all(path.suffix in COMMENTS for path in _files())


def test_no_file_names_an_address_outside_a_comment() -> None:
    found = []
    for path in _files():
        text = path.read_text(encoding="utf-8")
        for pattern in COMMENTS[path.suffix]:
            text = pattern.sub("", text)
        if ADDRESS.search(text):
            found.append(path.name)
    assert not found, found


def test_nothing_from_the_server_becomes_html() -> None:
    for path in _files():
        if path.suffix in {".js", ".html"}:
            text = path.read_text(encoding="utf-8")
            assert not [sink for sink in HTML_SINKS if sink in text], path.name


def test_the_page_loads_its_own_module_and_style_only() -> None:
    page = (WEB / "index.html").read_text(encoding="utf-8")

    assert re.search(r'<script type="module" src="/app\.js"></script>', page)
    assert re.search(r'<link rel="stylesheet" href="/style\.css">', page)
    assert "<style" not in page and " style=" not in page
    assert "<script>" not in page


def test_a_free_question_offers_the_proposals_then_an_other_option_that_opens_the_field() -> None:
    text = (WEB / "app.js").read_text(encoding="utf-8")

    assert "question.proposals" in text
    assert "Autre, je l'écris" in text
    assert "proposé par CELIAN" in text
    # Same controls as a choice question: a fieldset, a legend, labels, radios.
    assert '"legend"' in text
    assert "proposal-other" in text
    assert ".focus()" in text


def test_the_proposals_use_the_style_of_the_choices_and_add_no_effect() -> None:
    css = re.sub(r"/\*.*?\*/", "", (WEB / "style.css").read_text(encoding="utf-8"), flags=re.DOTALL)

    assert "animation" not in css and "transition" not in css
    assert "box-shadow" not in css and "gradient" not in css
