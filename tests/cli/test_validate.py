"""`celian validate` (spec 002, T024, T048; FR-004, FR-005, FR-006; SC-001, SC-002; US-003).

Output: `ok: <spec>: valid, N bricks resolved` and code 0, or one `error:
<file>: <path>: [<rule>] <reason>` line per error and code 1, or code 2 when
the environment refuses (a tool below its floor, a schema or a catalog that
cannot be read). Warnings (`warning: ...`) never change the code. The command
creates no file.

The tests run on the real catalog: the example specs of the repository resolve
against it (decision of the DSI of 2026-12-02, E5b-1).
"""

from __future__ import annotations

import json
import re
import shutil
import tomllib
from importlib.metadata import PackageNotFoundError
from pathlib import Path

import pytest
import yaml
from celian import cli, environment
from celian_catalog_testing import REAL_CATALOG, build_catalog

REPO = Path(__file__).resolve().parents[2]
VALID = sorted((REPO / "schema" / "examples" / "valid").glob("*.yaml"))
INVALID = sorted((REPO / "schema" / "examples" / "invalid").glob("*.yaml"))
EXPECT = re.compile(r"^#\s+expect: (\S+) (\S+)\s*$")
CATALOG_DIRECTIVE = re.compile(r"^#\s+catalog: (\S+)\s*$")
ERROR_LINE = re.compile(r"^error: (?P<file>[^:]+): (?P<path>/\S*): \[(?P<rule>[^\]]+)\] (?P<why>.+)$")
OK_LINE = re.compile(r"^ok: (?P<file>.+): valid, (?P<count>\d+) bricks resolved$")
GOLDEN = REPO / "schema" / "examples" / "valid" / "golden.yaml"


@pytest.fixture(autouse=True)
def _default_catalog(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "DEFAULT_CATALOG", REAL_CATALOG)


def _run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    code = cli.main(["validate", *args])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _errors(stderr: str) -> list[tuple[str, str, str]]:
    found = []
    for line in stderr.splitlines():
        if line.startswith("warning: "):
            continue
        match = ERROR_LINE.match(line)
        assert match, f"not an error line: {line!r}"
        found.append((match["path"], match["rule"], match["why"]))
    return found


def _expected(path: Path) -> list[tuple[str, str]]:
    found = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = EXPECT.match(line)
        if match:
            found.append((match.group(1), match.group(2)))
    return sorted(found)


def _catalog_directive(path: Path) -> str | None:
    for line in path.read_text(encoding="utf-8").splitlines():
        match = CATALOG_DIRECTIVE.match(line)
        if match:
            return match.group(1)
    return None


def _bricks_expected(path: Path) -> int:
    """Count the distinct bricks from the data model, independently of the code."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    targets, profile = data["targets"], data.get("profile")
    local_standard = "local" in targets and profile == "standard"
    base = 5  # database, cache, gateway, secrets, kubernetes-cluster
    gitops = 1 if "gcp" in targets or local_standard else 0
    return base + gitops + (2 if local_standard else 0)


def _spec(tmp_path: Path, text: str, name: str = "spec.yaml") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


@pytest.mark.parametrize("path", VALID, ids=lambda path: path.name)
def test_a_valid_example_prints_ok_with_the_brick_count_and_exits_zero(
    path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, err = _run(capsys, str(path))

    assert code == 0
    match = OK_LINE.match(out.rstrip("\n"))
    assert match, out
    assert match["file"] == str(path)
    assert int(match["count"]) == _bricks_expected(path)
    assert all(line.startswith("warning: ") for line in err.splitlines())


@pytest.mark.parametrize("path", INVALID, ids=lambda path: path.name)
def test_an_invalid_example_exits_one_with_the_announced_errors(
    path: Path, capsys: pytest.CaptureFixture[str], tmp_path_factory: pytest.TempPathFactory
) -> None:
    directive = _catalog_directive(path)
    extra = ()
    if directive:
        extra = ("--catalog", str(build_catalog(tmp_path_factory.mktemp("variant"), directive)))

    code, out, err = _run(capsys, *extra, str(path))

    assert code == 1
    assert out == ""
    assert [(where, rule) for where, rule, _ in _errors(err)] == _expected(path)


def test_each_error_line_names_the_file_as_given(
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = REPO / "schema" / "examples" / "invalid" / "unknown-key.yaml"

    _, _, err = _run(capsys, str(path))

    assert all(line.startswith(f"error: {path}: ") for line in err.splitlines())


def test_three_errors_come_out_in_one_pass_sorted_by_path(
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = REPO / "schema" / "examples" / "invalid" / "three-errors.yaml"

    code, _, err = _run(capsys, str(path))

    paths = [where for where, _, _ in _errors(err)]
    assert code == 1
    assert paths == ["/hosting/database/mode", "/project/name", "/targets/1"]


def test_a_missing_schema_version_is_named(capsys: pytest.CaptureFixture[str]) -> None:
    path = REPO / "schema" / "examples" / "invalid" / "schema-version-missing.yaml"

    _, _, err = _run(capsys, str(path))

    [(where, rule, why)] = _errors(err)
    assert (where, rule) == ("/", "required")
    assert "schema_version" in why


def test_an_unknown_schema_version_is_named_with_the_known_one(
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = REPO / "schema" / "examples" / "invalid" / "schema-version-unknown.yaml"

    _, _, err = _run(capsys, str(path))

    [(where, rule, why)] = _errors(err)
    assert (where, rule) == ("/schema_version", "const")
    assert "unknown" in why
    assert "1" in why


def test_a_target_outside_the_matrix_says_why(capsys: pytest.CaptureFixture[str]) -> None:
    path = REPO / "schema" / "examples" / "invalid" / "target-outside-matrix.yaml"

    _, _, err = _run(capsys, str(path))

    [(where, rule, why)] = _errors(err)
    assert (where, rule) == ("/targets/1", "enum")
    assert "outside the MVP matrix" in why
    assert "'aws'" in why


@pytest.mark.parametrize(
    ("name", "where", "needle"),
    [
        ("hosting-without-gcp.yaml", "/hosting", "gcp"),
        ("profile-without-local.yaml", "/profile", "local"),
        ("gcp-without-hosting.yaml", "/", "hosting"),
        ("hosting-missing-brick.yaml", "/hosting", "'"),
        ("hosting-extra-brick.yaml", "/hosting", "'"),
    ],
)
def test_a_target_rule_message_names_the_target_or_the_brick(
    name: str, where: str, needle: str, capsys: pytest.CaptureFixture[str]
) -> None:
    path = REPO / "schema" / "examples" / "invalid" / name

    _, _, err = _run(capsys, str(path))

    [(found, _, why)] = _errors(err)
    assert found == where
    assert needle in why


def test_a_forbidden_key_message_is_readable_not_the_raw_schema_text(
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = REPO / "schema" / "examples" / "invalid" / "profile-without-local.yaml"

    _, _, err = _run(capsys, str(path))

    [(_, _, why)] = _errors(err)
    assert "should not be valid under" not in why
    assert "not allowed" in why


def test_a_reason_that_ends_with_a_line_break_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = GOLDEN.read_text(encoding="utf-8").replace(
        "    reason: Seule option couverte par la matrice, aucune équipe pour exploiter une base.\n",
        "    reason: |\n      Une seule ligne.\n",
        1,
    )
    assert "Une seule ligne." in text
    path = _spec(tmp_path, text)

    code, _, err = _run(capsys, str(path))

    assert code == 1
    assert [(where, rule) for where, rule, _ in _errors(err)] == [
        ("/hosting/database/reason", "trailing-newline")
    ]


def test_a_duplicate_key_is_refused_before_the_schema_runs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _spec(tmp_path, GOLDEN.read_text(encoding="utf-8") + "profile: lite\n")

    code, _, err = _run(capsys, str(path))

    assert code == 1
    assert [(where, rule) for where, rule, _ in _errors(err)] == [("/profile", "duplicate-key")]


def test_a_missing_spec_file_is_an_error_line_with_code_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _, err = _run(capsys, str(tmp_path / "absent.yaml"))

    assert code == 1
    assert [(where, rule) for where, rule, _ in _errors(err)] == [("/", "file-read")]


def test_the_format_checker_is_active(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    schema = tmp_path / "date.schema.json"
    shutil.copy(REPO / "schema" / "catalog-entry.schema.json", tmp_path)
    schema.write_text(
        json.dumps(
            {
                "$schema": "https://json-schema.org/draft/2020-12/schema",
                "type": "object",
                "properties": {"day": {"type": "string", "format": "date"}},
            }
        ),
        encoding="utf-8",
    )
    bad = _spec(tmp_path, "day: '2026-02-30'\n", "bad.yaml")
    good = _spec(tmp_path, "day: '2026-02-28'\n", "good.yaml")

    bad_code, _, bad_err = _run(capsys, "--schema", str(schema), str(bad))
    _, _, good_err = _run(capsys, "--schema", str(schema), str(good))

    assert bad_code == 1
    assert [(where, rule) for where, rule, _ in _errors(bad_err)] == [("/day", "format")]
    # The schema accepts the good file; the resolution then refuses it, a spec with no targets.
    assert [where for where, _, _ in _errors(good_err)] == ["/targets"]


def test_validate_creates_no_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    work = tmp_path / "work"
    work.mkdir()
    spec = _spec(work, GOLDEN.read_text(encoding="utf-8"))
    broken = _spec(work, "a: 1\na: 2\n", "broken.yaml")
    monkeypatch.chdir(work)
    before = sorted(path.name for path in work.rglob("*"))

    _run(capsys, str(spec))
    _run(capsys, str(broken))

    assert sorted(path.name for path in work.rglob("*")) == before


def test_an_unreadable_schema_exits_two_and_names_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, err = _run(capsys, "--schema", str(tmp_path / "absent.json"), str(GOLDEN))

    assert code == 2
    assert out == ""
    assert "schema" in err
    assert "absent.json" in err
    assert err.startswith("environment: ")


def test_a_schema_that_is_not_json_exits_two(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    broken = _spec(tmp_path, "{not json", "broken.schema.json")

    code, _, err = _run(capsys, "--schema", str(broken), str(GOLDEN))

    assert code == 2
    assert "schema" in err


def test_validate_without_a_spec_argument_exits_two() -> None:
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["validate"])

    assert excinfo.value.code == 2


# Environment floors (FR-017; ADR-002, condition 1). The versions are simulated.


def _simulate(
    monkeypatch: pytest.MonkeyPatch,
    python: tuple[int, int, int] = (3, 12, 0),
    copier: str | None = "9.19.1",
    jinja2: str | None = "3.1.6",
) -> None:
    versions = {"copier": copier, "jinja2": jinja2}
    monkeypatch.setattr(environment, "python_version", lambda: python)
    monkeypatch.setattr(environment, "installed_version", lambda name: versions[name])


def test_the_floors_themselves_are_accepted(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _simulate(monkeypatch)

    code, _, _ = _run(capsys, str(GOLDEN))

    assert code == 0


@pytest.mark.parametrize(
    ("changes", "named"),
    [
        ({"python": (3, 11, 9)}, "Python"),
        ({"copier": "9.19.0"}, "Copier"),
        ({"jinja2": "3.1.5"}, "Jinja2"),
        ({"copier": None}, "Copier"),
        ({"jinja2": None}, "Jinja2"),
    ],
    ids=["python", "copier", "jinja2", "copier-missing", "jinja2-missing"],
)
def test_a_tool_below_its_floor_exits_two_and_names_it(
    changes: dict[str, object],
    named: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _simulate(monkeypatch, **changes)  # type: ignore[arg-type]

    code, out, err = _run(capsys, str(GOLDEN))

    assert code == 2
    assert out == ""
    assert named in err
    assert err.startswith("environment: ")


def test_an_environment_problem_wins_over_a_spec_problem(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _simulate(monkeypatch, python=(3, 11, 0))
    broken = REPO / "schema" / "examples" / "invalid" / "three-errors.yaml"

    code, _, err = _run(capsys, str(broken))

    assert code == 2
    assert err.startswith("environment: ")
    assert "error:" not in err


def test_the_missing_package_case_is_what_importlib_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def absent(name: str) -> str:
        raise PackageNotFoundError(name)

    monkeypatch.setattr(environment, "_metadata_version", absent)

    assert environment.installed_version("copier") is None


def test_the_floors_are_the_ones_of_pyproject() -> None:
    with (REPO / "apps" / "cli" / "pyproject.toml").open("rb") as handle:
        project = tomllib.load(handle)["project"]
    declared = {
        match.group(1): match.group(2)
        for text in project["dependencies"]
        if (match := re.match(r"([A-Za-z0-9_.-]+) >= ([0-9.]+)", text))
    }

    assert declared["copier"] == environment.COPIER_FLOOR
    assert declared["jinja2"] == environment.JINJA2_FLOOR
    assert project["requires-python"].replace(" ", "") == ">=" + ".".join(
        str(part) for part in environment.PYTHON_FLOOR
    )


# Resolution against the catalog (T048; FR-008).


def test_the_golden_spec_resolves_eight_bricks(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = _run(capsys, str(GOLDEN))

    assert code == 0
    assert out == f"ok: {GOLDEN}: valid, 8 bricks resolved\n"



def test_the_catalog_option_replaces_the_default_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    variant = build_catalog(tmp_path / "variant", "database-not-offered")

    code, out, err = _run(capsys, "--catalog", str(variant), str(GOLDEN))

    assert code == 1
    assert out == ""
    assert ("/hosting/database/mode", "not-offered") in [
        (where, rule) for where, rule, _ in _errors(err)
    ]


def test_the_default_catalog_is_read_when_the_option_is_absent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    variant = build_catalog(tmp_path / "variant", "without-cache")
    monkeypatch.setattr(cli, "DEFAULT_CATALOG", variant)

    code, _, err = _run(capsys, str(GOLDEN))

    assert code == 1
    assert ("/hosting/cache/mode", "no-entry") in [(w, r) for w, r, _ in _errors(err)]


def test_a_catalog_that_cannot_be_read_exits_two_and_names_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, err = _run(capsys, "--catalog", str(tmp_path / "nowhere"), str(GOLDEN))

    assert code == 2
    assert out == ""
    assert err.startswith("environment: ")
    assert "nowhere" in err


def test_a_catalog_problem_wins_over_a_spec_problem(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    broken = REPO / "schema" / "examples" / "invalid" / "three-errors.yaml"

    code, _, err = _run(capsys, "--catalog", str(tmp_path / "nowhere"), str(broken))

    assert code == 2
    assert "error:" not in err


def test_a_spec_the_schema_refuses_is_not_resolved(capsys: pytest.CaptureFixture[str]) -> None:
    broken = REPO / "schema" / "examples" / "invalid" / "three-errors.yaml"

    _, _, err = _run(capsys, str(broken))

    assert {rule for _, rule, _ in _errors(err)}.isdisjoint(
        {"no-entry", "abstract-value", "pending", "status", "not-covered", "not-offered"}
    )



def test_validate_with_a_catalog_still_creates_no_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)

    _run(capsys, "--catalog", str(REAL_CATALOG), str(GOLDEN))

    assert sorted(work.rglob("*")) == []


def test_the_resolution_examples_exist_and_are_marked_as_such() -> None:
    names = {
        "self-hosted-not-covered.yaml": "not-covered",
        "brick-without-entry.yaml": "no-entry",
        "option-not-offered.yaml": "not-offered",
        "blocking-pending.yaml": "pending",
    }
    for name, rule in names.items():
        path = REPO / "schema" / "examples" / "invalid" / name
        text = path.read_text(encoding="utf-8")
        assert "# stage: resolution" in text, name
        assert [found for _, found in _expected(path)] == [rule], name


def test_no_message_of_the_cli_is_in_french() -> None:
    """E1-10: the messages are in English, like the code and the contract."""
    sources = sorted((REPO / "apps" / "cli" / "src" / "celian").glob("*.py"))
    french = re.compile(r"hors matrice|pas encore|livrée|seules les cibles|sont couvertes")

    offenders = [path.name for path in sources if french.search(path.read_text(encoding="utf-8"))]

    assert offenders == []


# Open fields that do not block (decision of the DSI of 2026-12-02; E5b-1, E5a-24, E5a-27).

WARNING_LINE = re.compile(
    r"^warning: (?P<brick>\S+) on (?P<target>local|gcp): (?P<field>\S+) open, owner (?P<owner>\S+)$"
)


def test_every_valid_example_resolves_against_the_real_catalog(
    capsys: pytest.CaptureFixture[str],
) -> None:
    for path in VALID:
        code, out, _ = _run(capsys, "--catalog", str(REAL_CATALOG), str(path))

        assert code == 0, path.name
        assert OK_LINE.match(out.rstrip("\n")), path.name


def test_every_open_field_of_the_chosen_option_is_a_warning_of_one_line(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, out, err = _run(capsys, str(GOLDEN))

    lines = err.splitlines()
    assert code == 0
    assert out.startswith("ok: ")
    assert lines
    assert all(WARNING_LINE.match(line) for line in lines), lines


def test_the_warnings_name_the_fields_that_were_blocking_before(
    capsys: pytest.CaptureFixture[str],
) -> None:
    expected = {
        "warning: cache on gcp: token-producer open, owner OPS",
        "warning: cache on gcp: auth-policy open, owner SECU",
        "warning: cache on gcp: psc-ports open, owner OPS",
        "warning: identity on local: quay-via-zot open, owner OPS",
        "warning: kubernetes-cluster on local: mirror-layout open, owner OPS",
    }

    code, _, err = _run(capsys, str(GOLDEN))

    assert code == 0
    assert expected <= set(err.splitlines())


def test_a_warning_is_given_once_and_the_order_is_stable(
    capsys: pytest.CaptureFixture[str],
) -> None:
    _, _, first = _run(capsys, str(GOLDEN))
    _, _, second = _run(capsys, str(GOLDEN))

    lines = first.splitlines()
    assert first == second
    assert len(lines) == len(set(lines))


def test_a_spec_that_does_not_aim_at_gcp_gets_no_gcp_warning(
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = REPO / "schema" / "examples" / "valid" / "local-lite.yaml"

    _, _, err = _run(capsys, str(path))

    assert " on gcp: " not in err
