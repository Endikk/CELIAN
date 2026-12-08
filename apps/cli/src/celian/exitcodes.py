"""Exit codes of the CLI (contracts/cli.md), shared by every command.

EXIT_CONFLICT is for `update`: the update is written and conflicts are left to
resolve (contracts/cli-update.md of spec 003, decision of the DSI of
2026-12-03, which extends D9). `check` gives code 3 the same sense, a person
must act, under the name EXIT_HUMAN (specs/004-claude-code-plugin/research.md,
RS-07).
"""

from __future__ import annotations

EXIT_OK = 0
EXIT_REFUSED = 1
EXIT_ENVIRONMENT = 2
EXIT_CONFLICT = 3
EXIT_HUMAN = EXIT_CONFLICT
