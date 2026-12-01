"""`celian validate` (spec 002, T024; FR-004, FR-005, FR-006; SC-001, SC-002; US-003).

Output: `ok: <spec>: valid` and code 0, or one `error: <file>: <path>: [<rule>]
<reason>` line per error and code 1, or code 2 when the environment refuses.
The command creates no file.
"""

from __future__ import annotations

import json
import re
import tomllib
from importlib.metadata import PackageNotFoundError
from pathlib import Path

import pytest
from celian import cli, environment

REPO = Path(__file__).resolve().parents[2]
VALID = sorted((REPO / "schema" / "examples" / "valid").glob("*.yaml"))
INVALID = sorted((REPO / "schema" / "examples" / "invalid").glob("*.yaml"))
EXPECT = re.compile(r"^#\s+expect: (\S+) (\S+)\s*$")
ERROR_LINE = re.compile(r"^error: (?P<file>[^:]+): (?P<path>/\S*): \[(?P<rule>[^\]]+)\] (?P<why>.+)$")
GOLDEN = REPO / "schema" / "examples" / "valid" / "golden.yaml"


def _run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    code = cli.main(["validate", *args])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _errors(stderr: str) -> list[tuple[str, str, str]]:
    found = []
    for line in stderr.splitlines():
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


def _spec(tmp_path: Path, text: str, name: str = "spec.yaml") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


@pytest.mark.parametrize("path", VALID, ids=lambda path: path.name)
def test_a_valid_example_prints_ok_and_exits_zero(
    path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, err = _run(capsys, str(path))

    assert code == 0
    assert out == f"ok: {path}: valid\n"
    assert err == ""


@pytest.mark.parametrize("path", INVALID, ids=lambda path: path.name)
def test_an_invalid_example_exits_one_with_the_announced_errors(
    path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, err = _run(capsys, str(path))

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
    assert "hors matrice du MVP" in why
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
    good_code, _, _ = _run(capsys, "--schema", str(schema), str(good))

    assert bad_code == 1
    assert [(where, rule) for where, rule, _ in _errors(bad_err)] == [("/day", "format")]
    assert good_code == 0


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
    with (REPO / "cli" / "pyproject.toml").open("rb") as handle:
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
