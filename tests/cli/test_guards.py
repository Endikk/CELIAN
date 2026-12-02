"""The guards of `celian generate` (spec 002, T055; FR-010, FR-011; ADR-002, conditions 1, 3, 5, 6, 7; R-23).

Every guard refuses before any rendering: exit code 2, one `environment:` line
that names the condition, and nothing created.
"""

from __future__ import annotations

import importlib.metadata
from pathlib import Path
from typing import Any

import pytest
from celian import cli, environment
from celian import generate as generate_module
from generate_testing import GOLDEN_SPEC, MINI, Blueprint, make_blueprint, request

pytestmark = pytest.mark.usefixtures("isolated_environment")

CONDITION_1 = "ADR-002, condition 1"


@pytest.fixture
def blueprint(tmp_path: Path) -> Blueprint:
    return make_blueprint(tmp_path)


def _refused(
    capsys: pytest.CaptureFixture[str], blueprint: Blueprint, destination: Path, **overrides: Any
) -> str:
    code = generate_module.generate(request(blueprint, destination, **overrides))
    captured = capsys.readouterr()
    assert code == 2, captured.err
    assert "Traceback" not in captured.err
    assert not destination.exists()
    return captured.err


def _installed(monkeypatch: pytest.MonkeyPatch, **versions: str) -> None:
    real = importlib.metadata.version

    def fake(name: str) -> str:
        return versions.get(name, real(name))

    monkeypatch.setattr(environment, "_metadata_version", fake)


def test_copier_below_the_floor_refuses_and_names_the_condition(
    blueprint: Blueprint, tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: Any
) -> None:
    _installed(monkeypatch, copier="9.18.0")

    err = _refused(capsys, blueprint, tmp_path / "out")

    assert "Copier 9.18.0 is below the minimum" in err
    assert CONDITION_1 in err


def test_jinja2_below_the_floor_refuses_and_names_the_condition(
    blueprint: Blueprint, tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: Any
) -> None:
    _installed(monkeypatch, jinja2="3.1.5")

    err = _refused(capsys, blueprint, tmp_path / "out")

    assert "Jinja2 3.1.5 is below the minimum" in err
    assert CONDITION_1 in err


def test_python_below_the_floor_refuses_and_names_the_condition(
    blueprint: Blueprint, tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: Any
) -> None:
    monkeypatch.setattr(environment, "python_version", lambda: (3, 11, 9))

    err = _refused(capsys, blueprint, tmp_path / "out")

    assert "Python 3.11.9 is below the minimum 3.12" in err
    assert "ADR-002" in err or "ADR-003" in err
    assert "condition" in err


@pytest.mark.parametrize("key", ["_tasks", "_migrations", "_jinja_extensions"])
def test_blueprint_with_an_executable_key_in_copier_yml_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], key: str
) -> None:
    body = "  - jinja2_ansible_filters.AnsibleCoreFiltersExtension" if "jinja" in key else "  - echo"
    blueprint = make_blueprint(tmp_path, extra_config=f"\n{key}:\n{body}\n")

    err = _refused(capsys, blueprint, tmp_path / "out")

    assert key in err
    assert "ADR-002, condition 6" in err


@pytest.mark.parametrize("key", ["_tasks", "_migrations", "_jinja_extensions"])
def test_blueprint_with_an_executable_key_in_a_jinja_file_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], key: str
) -> None:
    blueprint = make_blueprint(
        tmp_path, extra_files={f"{MINI}/hidden.txt.jinja": f"{{# {key} #}}\n"}
    )

    err = _refused(capsys, blueprint, tmp_path / "out")

    assert key in err
    assert "hidden.txt.jinja" in err
    assert "ADR-002, condition 6" in err


def test_blueprint_that_includes_another_config_file_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    blueprint = make_blueprint(
        tmp_path,
        extra_config="\nmore: !include more.yml\n",
        extra_files={"more.yml": "_tasks:\n  - echo\n"},
    )

    err = _refused(capsys, blueprint, tmp_path / "out")

    assert "!include" in err
    assert "ADR-002, condition 6" in err


def test_blueprint_that_changes_the_template_suffix_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    blueprint = make_blueprint(tmp_path, extra_config='\n_templates_suffix: ".tpl"\n')

    err = _refused(capsys, blueprint, tmp_path / "out")

    assert "_templates_suffix" in err
    assert "ADR-002, condition 6" in err


def test_a_source_that_is_not_the_celian_blueprint_is_refused(
    blueprint: Blueprint, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    other = make_blueprint(tmp_path, name="other")

    err = _refused(capsys, blueprint, tmp_path / "out", source=other.path)

    assert "not the blueprint of the CELIAN repository" in err
    assert "ADR-002, condition 3" in err


@pytest.mark.parametrize(
    "ref",
    ["v1.0.0", "main", "HEAD", "abc1234", "g" * 40, "a" * 39, "a" * 41],
    ids=["tag", "branch", "head", "abbreviated", "not-hex", "too-short", "too-long"],
)
def test_blueprint_ref_that_is_not_a_full_commit_sha_is_refused(
    blueprint: Blueprint, tmp_path: Path, capsys: pytest.CaptureFixture[str], ref: str
) -> None:
    err = _refused(capsys, blueprint, tmp_path / "out", blueprint_ref=ref)

    assert "--blueprint-ref" in err
    assert "40" in err
    assert "ADR-002, condition 3" in err


def test_the_abbreviated_sha_of_a_real_commit_is_refused_too(
    blueprint: Blueprint, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    err = _refused(capsys, blueprint, tmp_path / "out", blueprint_ref=blueprint.sha[:12])

    assert "--blueprint-ref" in err


def test_the_command_line_has_no_trust_option(tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["generate", str(GOLDEN_SPEC), str(tmp_path / "out"), "--trust"])

    assert excinfo.value.code == 2


class _CopierSpy:
    """Stands for `run_copy`: records the call and the settings it would read."""

    def __init__(self) -> None:
        self.kwargs: dict[str, Any] = {}
        self.settings_path: str | None = None
        self.settings_text: str | None = None

    def __call__(self, src_path: str, dst_path: Path, **kwargs: Any) -> None:
        import os

        self.kwargs = kwargs
        self.settings_path = os.environ.get("COPIER_SETTINGS_PATH")
        assert self.settings_path is not None
        self.settings_text = Path(self.settings_path).read_text(encoding="utf-8")
        Path(dst_path).mkdir(parents=True)
        (Path(dst_path) / "file.txt").write_text("x\n", encoding="utf-8")


def test_copier_is_called_without_trust_and_with_a_settings_file_without_a_trust_list(
    blueprint: Blueprint,
    tmp_path: Path,
    isolated_environment: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import os

    host = tmp_path / "host-with-trust.yml"
    host.write_text("trust:\n  - file:///\n", encoding="utf-8")
    monkeypatch.setenv("COPIER_SETTINGS_PATH", str(host))
    spy = _CopierSpy()
    monkeypatch.setattr("celian.copier_run.run_copy", spy)
    destination = tmp_path / "out"

    code = generate_module.generate(request(blueprint, destination))

    assert code == 0
    assert spy.kwargs.get("unsafe", False) is False
    assert "trust" not in spy.kwargs
    assert spy.settings_path != str(host)
    assert spy.settings_text is not None
    assert "trust" not in spy.settings_text
    assert not Path(spy.settings_path or "").exists()
    assert not Path(spy.settings_path or "").is_relative_to(destination)
    assert os.environ["COPIER_SETTINGS_PATH"] == str(host)


def test_the_settings_variable_is_unset_again_after_the_call(
    blueprint: Blueprint, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import os

    monkeypatch.delenv("COPIER_SETTINGS_PATH")
    monkeypatch.setattr("celian.copier_run.run_copy", _CopierSpy())

    code = generate_module.generate(request(blueprint, tmp_path / "out"))

    assert code == 0
    assert "COPIER_SETTINGS_PATH" not in os.environ
