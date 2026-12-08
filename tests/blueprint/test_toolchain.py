"""The environment of the blueprint-tests hook holds the tools of the blueprint.

Copier and Jinja2 come from apps/cli/requirements.lock (spec 002, T006; ADR-002,
condition 2). The same test keeps the hook from ending with no test collected,
which pytest reports as a failure, until the trials of step 2 arrive.
"""

from __future__ import annotations

from importlib.metadata import version

from packaging.version import Version


def test_copier_is_in_the_supported_range() -> None:
    assert Version("9.19.1") <= Version(version("copier")) < Version("10")


def test_jinja2_is_at_or_above_its_floor() -> None:
    assert Version(version("jinja2")) >= Version("3.1.6")
