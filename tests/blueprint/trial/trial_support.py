"""Constants and Git helpers shared by the trials of spec 002, step 2 (T009, T010)."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

FIXTURE = Path(__file__).resolve().parent / "fixture"
EXPECTED = Path(__file__).resolve().parent / "expected"

BASE_DATA: dict[str, Any] = {
    "project_name": "demo",
    "targets": ["local", "gcp"],
    "owners": ["@alice", "@bob"],
    "resolved": {
        "database": {
            "local": {"service": "postgres", "mode": "oss"},
            "gcp": {"service": "cloud-sql", "mode": "managed"},
        },
        "cache": {"local": {"service": "valkey", "mode": "oss"}},
    },
}


@dataclass(frozen=True)
class TemplateRepo:
    path: Path
    sha: str


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


def init_repo(path: Path) -> str:
    """Create a repository from the files already in `path`; return the full SHA."""
    git(path, "init", "-q", "-b", "main")
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", "template")
    return git(path, "rev-parse", "HEAD")


def add_commit(repo: Path) -> str:
    """Add one commit on top of the template and return its full SHA."""
    (repo / "docs").mkdir(exist_ok=True)
    (repo / "docs" / "bump.txt").write_text("bump\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "bump")
    return git(repo, "rev-parse", "HEAD")
