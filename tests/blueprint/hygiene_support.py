"""Checks of the hygiene of the blueprint templates (spec 002, T064; FR-009, FR-010; RS-02; ADR-002, condition 6; S23).

Pure functions over a blueprint folder and the text of `copier.yml`, so that
the test module can run each one on the real blueprint and on a small broken
tree, to prove that it fails when it should.

Rules:

- a `.jinja` file holds at least one variable (`{{`) or one condition (`{%`);
- the suffix never sits inside a condition of a file name, and a folder never
  carries it;
- `copier.yml`, read as a YAML tree by `celian.copier_config`, sets no
  top-level key that starts with `_` outside the white list and carries no
  non-standard tag (so no `!include`); no `.jinja` file names `_tasks`,
  `_migrations` or `_jinja_extensions`;
- the blueprint folder holds no link and no submodule (ADR-002, condition 6);
- no `.jinja` file holds an image digest (`sha256:` and 64 hexadecimal
  characters), except the lines named in ALLOWED_DIGEST_LINES (RS-02, S23).
"""

from __future__ import annotations

import re
from pathlib import Path

from celian.copier_config import read_config, special_entries
from celian.gitrun import run_git

SUFFIX = ".jinja"
CONDITION = "ADR-002, condition 6"
SYNTAX = re.compile(r"\{\{|\{%")
EXECUTABLE = re.compile(r"(^|[^A-Za-z0-9_])(_tasks|_migrations|_jinja_extensions)([^A-Za-z0-9_]|$)", re.MULTILINE)
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
KUSTOMIZE_TEST = "policy/{% if 'local' in targets %}kustomize_sources_test.rego{% endif %}.jinja"
SCAN_REPORT_CASES = (
    "tests/scan-reports/cases/arm64-missing/report.json.jinja",
    "tests/scan-reports/cases/built-image-clean/report.json.jinja",
    "tests/scan-reports/cases/built-image-high/report.json.jinja",
    "tests/scan-reports/cases/empty-report/report.json.jinja",
    "tests/scan-reports/cases/eosl-image/report.json.jinja",
)
IMAGE_ID_LINE = '"ImageID": "sha256:' + "2" * 64 + '",'
LOCAL_TESTS = "{% if 'local' in targets %}local{% endif %}/tests"
# The empty layer of the offline trial (a constant of the OCI image format, not an
# image of the project) and the fake image id of the mirror fake of the preflight
# tests (E11-16): neither is a reference that Renovate reads.
OFFLINE_EMPTY_BLOB_LINE = 'OFFLINE_EMPTY_BLOB="sha256:44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a"'
FAKE_IMAGE_ID_LINE = (
    "{% raw %}  \"image inspect --format {{.Id}} \"*) printf 'sha256:" + "2" * 64 + "\\n' ;;{% endraw %}"
)
# The lines of a template that may hold a digest, by file and by stripped text
# (S23 does not read them): the two test inputs of the Kustomize source policy
# (a "digest" field of a kustomization, not an image reference that Renovate
# reads) and the image id of the five Trivy report fixtures (E8-13, E8-35).
ALLOWED_DIGEST_LINES = frozenset(
    {
        (KUSTOMIZE_TEST, 'accepted([kustomization({"images": [{"name": "ghcr.io/fluxcd/source-controller", "newTag": "v1.10.2", "digest": "sha256:1405a9e460833df9aff920664243c0df271f42be05e0bf38db31d2b7e9ebbaab"}]})])'),
        (KUSTOMIZE_TEST, 'denied_with([kustomization({"images": [{"name": "app", "newName": "example.invalid/app", "digest": "sha256:1405a9e460833df9aff920664243c0df271f42be05e0bf38db31d2b7e9ebbaab"}]})], "key \\"newName\\"")'),
        *((case, IMAGE_ID_LINE) for case in SCAN_REPORT_CASES),
        (f"{LOCAL_TESTS}/offline/lib/offline.sh.jinja", OFFLINE_EMPTY_BLOB_LINE),
        (f"{LOCAL_TESTS}/preflight/fakes/mirror/docker.jinja", FAKE_IMAGE_ID_LINE),
    }
)


def template_files(root: Path) -> list[Path]:
    return sorted(path for path in root.rglob(f"*{SUFFIX}") if path.is_file())


def _text(path: Path) -> str:
    return path.read_bytes().decode("utf-8", errors="replace")


def syntax_problems(root: Path) -> list[str]:
    return [
        f"{path.relative_to(root)}: a {SUFFIX} file holds no variable and no condition"
        for path in template_files(root)
        if not SYNTAX.search(_text(path))
    ]


def name_problems(root: Path) -> list[str]:
    problems: list[str] = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        for part in relative.parts:
            if path.is_dir() and part.endswith(SUFFIX):
                problems.append(f"{relative}: a folder never carries {SUFFIX}")
            body = part[: -len(SUFFIX)] if part.endswith(SUFFIX) else part
            if "{%" in body and SUFFIX in body:
                problems.append(f"{relative}: {SUFFIX} sits inside a condition of a name")
    return list(dict.fromkeys(problems))


def execution_problems(config: str, root: Path) -> list[str]:
    """The `copier.yml` is read as a YAML tree by the CLI reader (a regex on its text misses an escaped key or a `%TAG` tag)."""
    problems = [f"copier.yml {problem}" for problem in read_config(config).problems]
    for path in template_files(root):
        problems.extend(
            f"{path.relative_to(root)} names {match.group(2)}" for match in EXECUTABLE.finditer(_text(path))
        )
    return problems


def special_entry_problems(repo: Path, folder: str) -> list[str]:
    """Links and submodules under `folder`, from the index (`git ls-files -s -z`, as the guard reads `git ls-tree -r -z`)."""
    listing = run_git(repo, "ls-files", "-s", "-z", "--", folder)
    return [f"{path}: a {kind} ({CONDITION})" for kind, path in special_entries(listing)]


def digest_problems(root: Path) -> list[str]:
    problems: list[str] = []
    for path in template_files(root):
        relative = path.relative_to(root).as_posix()
        lines = _text(path).splitlines()
        if any(DIGEST.search(line) and (relative, line.strip()) not in ALLOWED_DIGEST_LINES for line in lines):
            problems.append(f"{relative}: a {SUFFIX} file holds an image digest")
    return problems


def all_problems(config: str, root: Path) -> list[str]:
    return [
        *syntax_problems(root),
        *name_problems(root),
        *execution_problems(config, root),
        *digest_problems(root),
    ]
