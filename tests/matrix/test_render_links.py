"""No link of a render leads nowhere, and a path to a document of CELIAN is a link at a fixed commit (spec 003, T021; FR-013; D27, RS-07).

Read on the five combinations, rendered by the CLI, in every Markdown file of
the render, outside the code blocks and the code spans:
- a relative link, resolved from the folder of the file that holds it (the way
  GitHub resolves it), stays under the root of the render and leads to a file
  or a folder of the render; its anchor, if any, is the identifier of a heading
  of the target;
- a link into the tree of CELIAN has the form
  https://github.com/Endikk/CELIAN/blob/<sha>/<path> (or /tree/ for a folder),
  with a commit of 40 hexadecimal characters, the same commit in the whole
  render, and the path exists at that commit. The bare address of the
  repository, the line of D6 at the top of docs/blueprint.md, stays allowed.
  The path is read at the commit when the history holds it, and in the working
  tree of CELIAN otherwise (a shallow clone in CI);
- a path to a document of CELIAN is never left in the prose without such a
  link: neither "spécification NNN de CELIAN" nor a code span that names a file
  or a folder of docs/, specs/, catalog/ or schema/ of CELIAN and no file of
  the render. The identifiers (ADR-NNN, RS-NN, Exx-yy) stay as they are (RS-07).

The identifier of a heading follows the rule of GitHub, "Section links" of
https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax
(read on 2026-12-03): letters in lower case, each space a hyphen, any other
whitespace or punctuation removed, markup removed, and "-1", "-2" appended to a
repeated identifier. The anchor is compared without regard to case.
"""

from __future__ import annotations

import importlib.util
import posixpath
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote

import pytest

BLUEPRINT_TESTS = Path(__file__).resolve().parents[1] / "blueprint"
if str(BLUEPRINT_TESTS) not in sys.path:
    sys.path.insert(0, str(BLUEPRINT_TESTS))

from render import EXAMPLES, REPO, rendered  # noqa: E402  (the helper of tests/blueprint)


def _blueprint_fixture():
    """The `isolated_environment` fixture of tests/blueprint/conftest.py, reused as it is."""
    path = BLUEPRINT_TESTS / "conftest.py"
    loaded = importlib.util.spec_from_file_location("blueprint_conftest_links", path)
    assert loaded is not None and loaded.loader is not None
    module = importlib.util.module_from_spec(loaded)
    loaded.loader.exec_module(module)
    return module.isolated_environment


isolated_environment = _blueprint_fixture()
pytestmark = pytest.mark.usefixtures("isolated_environment")

COMBINATIONS = {
    "local-lite": "local-lite.yaml",
    "local-standard": "local-standard.yaml",
    "both-lite": "both-lite.yaml",
    "both-standard": "golden.yaml",
    "gcp-only": "gcp-only.yaml",
}
ALL = sorted(COMBINATIONS)

CELIAN_ADDRESS = "https://github.com/Endikk/CELIAN"
CELIAN_URL = re.compile(re.escape(CELIAN_ADDRESS) + r"(?P<rest>[^\s)>\]]*)")
AT_COMMIT = re.compile(r"^/(?P<kind>blob|tree)/(?P<sha>[0-9a-f]{40})/(?P<path>[^#?]+?)/?(?:#[^#]*)?$")
# The folders of CELIAN that hold its documents, read with git ls-files.
CELIAN_DOCUMENTS = ("docs", "specs", "catalog", "schema")
FENCE = re.compile(r"^ {0,3}(```|~~~)")
HEADING = re.compile(r"^ {0,3}#{1,6}[ \t]+(?P<text>.*?)(?:[ \t]+#+)?[ \t]*$")
CODE_SPAN = re.compile(r"`[^`]*`")
INLINE_LINK = re.compile(r"!?\[(?P<text>[^\]]*)\]\((?P<target><[^>]*>|[^)\s]+)(?:[ \t]+\"[^\"]*\")?\)")
REFERENCE_DEFINITION = re.compile(r"^ {0,3}\[[^\]]+\]:[ \t]*(?P<target><[^>]*>|\S+)")
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
CELIAN_PHRASE = re.compile(r"spécification \d{3} de CELIAN", re.IGNORECASE)
PATH_SPAN = re.compile(r"`(?P<path>[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*/?)`")


def heading_id(text: str) -> str:
    """The anchor that GitHub gives to a heading of text `text`, before the suffix of a repeat."""
    text = INLINE_LINK.sub(lambda match: match.group("text"), text)
    text = text.strip().lower()
    return "".join("-" if char == " " else char for char in text if char.isalnum() or char in "- ")


def heading_ids(markdown: str) -> set[str]:
    """Every anchor of the headings of `markdown`, repeats numbered the way GitHub does."""
    seen: dict[str, int] = {}
    ids: set[str] = set()
    for _, line in _prose(markdown):
        match = HEADING.match(line)
        if match is None:
            continue
        base = heading_id(match.group("text"))
        count = seen.get(base, 0)
        seen[base] = count + 1
        ids.add(base if count == 0 else f"{base}-{count}")
    return ids


def _prose(markdown: str) -> list[tuple[int, str]]:
    """The lines outside code fences, with their numbers."""
    kept: list[tuple[int, str]] = []
    in_fence = False
    for number, line in enumerate(markdown.splitlines(), start=1):
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
            kept.append((number, line))
    return kept


def _outside_spans(line: str, start: int) -> bool:
    return not any(span.start() < start < span.end() for span in CODE_SPAN.finditer(line))


def _targets(line: str) -> list[str]:
    """The targets of the links of a prose line, the links written inside a code span left out."""
    found = [match.group("target") for match in INLINE_LINK.finditer(line) if _outside_spans(line, match.start())]
    definition = REFERENCE_DEFINITION.match(line)
    if definition is not None:
        found.append(definition.group("target"))
    return [target[1:-1] if target.startswith("<") and target.endswith(">") else target for target in found]


def _markdown_files(root: Path) -> list[str]:
    return sorted(
        path.relative_to(root).as_posix()
        for path in root.rglob("*.md")
        if path.is_file() and not {".git", "node_modules"} & set(path.relative_to(root).parts)
    )


def _project(name: str) -> Path:
    return rendered(EXAMPLES / COMBINATIONS[name])


def _relative_problem(root: Path, source: str, target: str) -> str | None:
    """Why the relative link `target` of file `source` leads nowhere, or None."""
    path, _, anchor = unquote(target).partition("#")
    resolved = posixpath.normpath(posixpath.join(posixpath.dirname(source), path)) if path else source
    if resolved == ".." or resolved.startswith("../"):
        return "which leaves the render"
    if not (root / resolved).exists():
        return f"absent from the render (resolved to {resolved})"
    if not anchor:
        return None
    if not resolved.endswith(".md") or not (root / resolved).is_file():
        return f"an anchor on {resolved}, which is not a Markdown file"
    if anchor.lower() not in {known.lower() for known in heading_ids((root / resolved).read_text(encoding="utf-8"))}:
        return f"an anchor that no heading of {resolved} carries"
    return None


@pytest.mark.parametrize("name", ALL)
def test_every_relative_link_leads_to_a_file_of_the_render(name: str) -> None:
    root = _project(name)
    problems: list[str] = []

    for source in _markdown_files(root):
        for number, line in _prose((root / source).read_text(encoding="utf-8")):
            for target in _targets(line):
                if SCHEME.match(target):
                    continue
                problem = _relative_problem(root, source, target)
                if problem is not None:
                    problems.append(f"{name}: {source}:{number} links to {target}, {problem}")

    assert problems == [], "\n".join(problems)


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, check=False)


@lru_cache(maxsize=None)
def _commit_in_history(sha: str) -> bool:
    return _git("cat-file", "-e", f"{sha}^{{commit}}").returncode == 0


@lru_cache(maxsize=None)
def _celian_problem(sha: str, kind: str, path: str) -> str | None:
    """Why `path` is not a file (blob) or a folder (tree) of CELIAN at `sha`, or None."""
    wanted = "file" if kind == "blob" else "folder"
    if _commit_in_history(sha):
        if _git("merge-base", "--is-ancestor", sha, "HEAD").returncode != 0:
            return f"commit {sha} is not in the history of this branch"
        found = _git("cat-file", "-t", f"{sha}:{path}")
        if found.returncode != 0 or found.stdout.strip() != kind:
            return f"{path} is no {wanted} of CELIAN at {sha}"
        return None
    local = REPO / path
    if not (local.is_file() if kind == "blob" else local.is_dir()):
        return f"{path} is no {wanted} of CELIAN (commit {sha} absent from this clone, working tree read)"
    return None


def _celian_urls(line: str) -> list[str]:
    return [match.group("rest") for match in CELIAN_URL.finditer(line) if _outside_spans(line, match.start())]


@pytest.mark.parametrize("name", ALL)
def test_every_link_into_celian_names_a_fixed_commit_where_the_path_exists(name: str) -> None:
    root = _project(name)
    problems: list[str] = []
    commits: set[str] = set()

    for source in _markdown_files(root):
        for number, line in _prose((root / source).read_text(encoding="utf-8")):
            for rest in _celian_urls(line):
                if rest in ("", "/"):
                    continue
                match = AT_COMMIT.match(rest)
                if match is None:
                    problems.append(f"{name}: {source}:{number} links to {CELIAN_ADDRESS}{rest}, without /blob/ or /tree/ and a commit of 40 characters")
                    continue
                commits.add(match.group("sha"))
                problem = _celian_problem(match.group("sha"), match.group("kind"), match.group("path"))
                if problem is not None:
                    problems.append(f"{name}: {source}:{number}: {problem}")

    if len(commits) > 1:
        problems.append(f"{name}: the links into CELIAN name {len(commits)} commits, one expected: {sorted(commits)}")
    assert problems == [], "\n".join(problems)


@lru_cache(maxsize=1)
def _celian_documents() -> frozenset[str]:
    """The files of the document folders of CELIAN, and every folder above them."""
    listed = _git("ls-files", "--", *CELIAN_DOCUMENTS)
    assert listed.returncode == 0, listed.stderr
    paths: set[str] = set()
    for file in listed.stdout.splitlines():
        parts = file.split("/")
        paths.update("/".join(parts[:end]) for end in range(1, len(parts) + 1))
    return frozenset(paths)


def _names_a_celian_document(written: str) -> bool:
    wanted = written.rstrip("/")
    return any(known == wanted or known.endswith("/" + wanted) for known in _celian_documents())


def _without_links_into_celian(line: str) -> str:
    def drop(match: re.Match[str]) -> str:
        target = match.group("target").strip("<>")
        if target.startswith(CELIAN_ADDRESS) and AT_COMMIT.match(target[len(CELIAN_ADDRESS) :]):
            return ""
        return match.group(0)

    return INLINE_LINK.sub(drop, line)


@pytest.mark.parametrize("name", ALL)
def test_no_path_to_a_document_of_celian_is_left_without_a_link(name: str) -> None:
    root = _project(name)
    problems: list[str] = []

    for source in _markdown_files(root):
        folder = posixpath.dirname(source)
        for number, line in _prose((root / source).read_text(encoding="utf-8")):
            text = _without_links_into_celian(line)
            for phrase in CELIAN_PHRASE.findall(CODE_SPAN.sub("", text)):
                problems.append(f"{name}: {source}:{number} names \"{phrase}\" without a link at a fixed commit")
            for match in PATH_SPAN.finditer(text):
                written = match.group("path")
                if "/" not in written.rstrip("/") and "." not in written:
                    continue
                if (root / written).exists() or (root / folder / written).exists():
                    continue
                if _names_a_celian_document(written):
                    problems.append(f"{name}: {source}:{number} names `{written}`, a document of CELIAN, without a link at a fixed commit")

    assert problems == [], "\n".join(problems)


@pytest.mark.parametrize(
    ("heading", "anchor"),
    [
        ("Démontage en deux temps", "démontage-en-deux-temps"),
        ("Contrôles de `task up`", "contrôles-de-task-up"),
        ("This'll be a _Helpful_ Section About the Greek Letter Θ!", "thisll-be-a-helpful-section-about-the-greek-letter-θ"),
    ],
)
def test_the_identifier_of_a_heading_follows_the_rule_of_github(heading: str, anchor: str) -> None:
    assert heading_id(heading) == anchor


def test_a_repeated_heading_gets_a_numbered_identifier() -> None:
    ids = heading_ids("# Notes\n\n## Notes\n\n```text\n# Notes\n```\n\n### Notes\n")

    assert ids == {"notes", "notes-1", "notes-2"}


def test_a_link_out_of_the_folder_of_its_file_is_resolved_from_there(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "gcp").mkdir()
    (tmp_path / "gcp" / "README.md").write_text("# GCP\n\n## Démontage en deux temps\n", encoding="utf-8")

    assert _relative_problem(tmp_path, "docs/blueprint.md", "gcp/README.md") is not None
    assert _relative_problem(tmp_path, "docs/blueprint.md", "../gcp/README.md") is None
    assert _relative_problem(tmp_path, "docs/blueprint.md", "../gcp/README.md#démontage-en-deux-temps") is None
    assert _relative_problem(tmp_path, "gcp/README.md", "../README.md#démontage-en-deux-temps") is not None
    assert _relative_problem(tmp_path, "README.md", "../outside.md") == "which leaves the render"
