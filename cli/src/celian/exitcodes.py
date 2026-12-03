"""Exit codes of the CLI (contracts/cli.md), shared by `validate`, `generate` and `update`.

EXIT_CONFLICT is for `update` only: the update is written and conflicts are
left to resolve (contracts/cli-update.md of spec 003, decision of the DSI of
2026-12-03, which extends D9).
"""

from __future__ import annotations

EXIT_OK = 0
EXIT_REFUSED = 1
EXIT_ENVIRONMENT = 2
EXIT_CONFLICT = 3
