"""`celian answers` never writes through a symbolic link (spec 004, S37-4).

The answers file and the spec are written in a temporary file of their own
folder, drawn by `tempfile.mkstemp`, then put in place by `os.replace`, as
`adr_project._write` and the lock of `update.py` do (E22-12): a link found at
a fixed temporary name is never followed. The answers file and the target of
`--out` are refused, code 2, when they are a link, a dead one included: a
cloned folder could point them at a file of the account.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from answers_testing import ACCOUNT, accept_defaults, answers_file, run, set_answer

VICTIM_TEXT = "# a file of the account\nexport KEPT=1\n"


def _victim(tmp_path: Path) -> Path:
    victim = tmp_path / "home" / ".zshrc"
    victim.parent.mkdir(parents=True)
    victim.write_text(VICTIM_TEXT, encoding="utf-8")
    return victim


def _complete(capsys: pytest.CaptureFixture[str], folder: Path) -> Path:
    answers = answers_file(folder)
    accept_defaults(capsys, answers, {"targets": "local", "profile": "lite"})
    return answers


def test_a_link_at_the_old_temporary_name_of_the_spec_is_not_followed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _complete(capsys, tmp_path / "clone")
    victim = _victim(tmp_path)
    spec = answers.parent / "celian-spec.yaml"
    trap = answers.parent / ".celian-spec.yaml.celian-tmp"
    trap.symlink_to(victim)

    result = run(capsys, str(answers), "--out", str(spec), *ACCOUNT)

    assert result.code == 0, result.err
    assert victim.read_text(encoding="utf-8") == VICTIM_TEXT
    assert trap.is_symlink()
    assert not spec.is_symlink() and spec.is_file()


def test_the_spec_leaves_no_temporary_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _complete(capsys, tmp_path / "clone")
    spec = answers.parent / "celian-spec.yaml"

    assert run(capsys, str(answers), "--out", str(spec), *ACCOUNT).code == 0

    # The folder of the answer files, made by --pending, keeps only its
    # .gitignore (S40-1, S41-4).
    assert sorted(path.name for path in answers.parent.iterdir()) == [
        ".celian-answer-files",
        "celian-answers.yaml",
        "celian-spec.yaml",
    ]
    folder = answers.parent / ".celian-answer-files"
    assert [path.name for path in folder.iterdir()] == [".gitignore"]


def test_a_spec_that_is_a_link_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _complete(capsys, tmp_path / "clone")
    victim = _victim(tmp_path)
    spec = answers.parent / "celian-spec.yaml"
    spec.symlink_to(victim)

    result = run(capsys, str(answers), "--out", str(spec), *ACCOUNT)

    assert result.code == 2
    assert "link" in result.err
    assert victim.read_text(encoding="utf-8") == VICTIM_TEXT
    assert spec.is_symlink()


def test_an_answers_file_that_is_a_link_is_refused_and_its_target_kept(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    elsewhere = answers_file(tmp_path / "elsewhere")
    assert set_answer(capsys, elsewhere, "targets", "local").code == 0
    kept = elsewhere.read_bytes()
    answers = answers_file(tmp_path / "clone")
    answers.symlink_to(elsewhere)

    result = set_answer(capsys, answers, "targets", "gcp", ("--pending", *ACCOUNT))

    assert result.code == 2
    assert "link" in result.err
    assert result.out == ""
    assert elsewhere.read_bytes() == kept
    assert answers.is_symlink()


def test_a_dead_link_as_answers_file_is_refused_and_nothing_created(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "home" / "created-by-celian"
    target.parent.mkdir(parents=True)
    answers = answers_file(tmp_path / "clone")
    answers.symlink_to(target)

    result = run(capsys, str(answers), "--pending", *ACCOUNT)

    assert result.code == 2
    assert "link" in result.err
    assert not target.exists()


def test_the_answers_file_is_replaced_and_leaves_no_temporary_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    assert set_answer(capsys, answers, "targets", "local").code == 0
    first = answers.stat().st_ino

    assert set_answer(capsys, answers, "profile", "lite").code == 0

    assert answers.stat().st_ino != first
    assert [path.name for path in answers.parent.iterdir()] == ["celian-answers.yaml"]
    assert answers.stat().st_mode & 0o777 == 0o644
