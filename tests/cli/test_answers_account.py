"""`celian answers --github-account`: the shape of a GitHub login, nothing else (spec 004, S37-10).

The skill reads the account with `gh api user --jq .login` and puts it on the
command line, so the server that `gh` asks writes a word of that line. The
skill passes it only when it has the shape of a login, and the CLI refuses
any other value, code 2, before it reads or writes anything. The rule, read
on 2026-12-07 at
<https://docs.github.com/en/enterprise-cloud@latest/admin/managing-iam/iam-configuration-reference/username-considerations-for-external-authentication>:
"Usernames for user accounts on GitHub can only contain alphanumeric
characters and dashes (`-`)", "normalized usernames also can't start or end
with a dash. They also can't contain two consecutive dashes", "must not exceed
39 characters" (RS-15 of spec 002). The value goes as `--github-account=VALUE`,
so that one starting with a dash reaches the check. A trailing line break is
no exception:
`$` of Python matches before one, so the pattern must hold the whole value.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from answers_testing import answers_file, run

LONGEST = "a" * 39


@pytest.mark.parametrize(
    "account",
    [
        "octo\n",
        "octo\r",
        "\nocto",
        "-octo",
        "octo-",
        "oc--to",
        LONGEST + "a",
        "",
        "a b",
        "$(id)",
        "`id`",
        "octo;id",
        "octo_dev",
        "öcto",
        "octo/core",
    ],
)
def test_an_account_that_is_not_a_github_login_is_refused_and_nothing_is_written(
    account: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")

    result = run(capsys, str(answers), "--pending", f"--github-account={account}")

    assert result.code == 2
    assert result.out == ""
    assert not answers.exists()


@pytest.mark.parametrize("account", ["octo", "Octo-Cat", "a1-b2-c3", LONGEST])
def test_a_github_login_is_taken(
    account: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")

    result = run(capsys, str(answers), "--pending", f"--github-account={account}")

    assert result.code == 0, result.err
