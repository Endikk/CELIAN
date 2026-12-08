"""What the CLI reports: one finding per problem, never an exception (spec 002, FR-004).

A finding renders as `error: <file>: <JSON pointer>: [<rule>] <reason>`, on one
line. The root of a document is "/". The format is the one of the catalog
check, with a JSON pointer in place of its slash-less path.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

ROOT_PATH = "/"


class Severity(Enum):
    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True)
class Finding:
    """A problem in one file, located by a JSON pointer and named by its rule."""

    severity: Severity
    file: str
    path: str
    rule: str
    message: str

    def render(self) -> str:
        return f"{self.severity.value}: {self.file}: {self.path}: [{self.rule}] {self.message}"


def error(file: str, path: str, rule: str, message: str) -> Finding:
    return Finding(Severity.ERROR, file, path, rule, message)


def pointer(parts: Iterable[str | int]) -> str:
    """Render ("targets", 1) as /targets/1 and the empty path as /."""
    return "/" + "/".join(str(part) for part in parts)


def has_errors(findings: Iterable[Finding]) -> bool:
    return any(finding.severity is Severity.ERROR for finding in findings)
