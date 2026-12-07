"""The one command that installs the pinned tools of a project (trial T022, E43-1).

`celian doctor` prints it for the missing tools that tests/tools/install.sh of
a render installs, those marked `pinned: true` in
plugin/data/prerequisites.yaml: on Linux and macOS, amd64 and arm64, at the
version that script pins, each archive checked against its SHA-256 before it
is opened. Before there is a project, doctor names the script of the golden
repo of the clone of CELIAN. Nothing here runs it: doctor starts no process,
and the closed table of toolrun.py is unchanged.

The folder of the tools is CELIAN_TOOLS_DIR, which the launcher of the plugin
sets to `${CLAUDE_PLUGIN_DATA}/tools` and puts first on the PATH of the CLI,
so that toolrun.clean_path keeps it (an absolute folder that exists, outside
the project) and `task`, `pre-commit` and the controls they run find the
pinned versions before any other. Without that variable, outside the plugin,
the command names a placeholder and says to put the folder first on the PATH.

The paths are quoted by shlex.quote alone, as update.py does: the line is
printed for a person or an agent to run, never run here.
"""

from __future__ import annotations

import os
import re
import shlex
from collections.abc import Sequence
from pathlib import Path

from celian.validate import REPO_ROOT

SCRIPT = Path("tests") / "tools" / "install.sh"
GOLDEN = REPO_ROOT / "golden" / "saas-b2b"
# What a line `missing:` says for such a tool, in place of its link.
PINNED_NOTE = "the install line below, at the version the project pins"
PLACEHOLDER = "<dir>"
# An absolute path in printable ASCII: it is printed on the terminal.
PRINTABLE_PATH = re.compile(r"/[\x20-\x7e]*")


def tools_dir() -> str | None:
    """CELIAN_TOOLS_DIR, or None when it is unset or not a printable absolute path."""
    value = os.environ.get("CELIAN_TOOLS_DIR", "")
    return value if PRINTABLE_PATH.fullmatch(value) else None


def install_command(root: Path, tools: Sequence[str]) -> str | None:
    """`bash <script> <folder> <tool>...` with the script of ROOT; None without a tool or a script."""
    script = root / SCRIPT
    if not tools or not script.is_file():
        return None
    folder = tools_dir()
    target = shlex.quote(folder) if folder is not None else PLACEHOLDER
    command = " ".join(("bash", shlex.quote(str(script)), target, *tools))
    if folder is None:
        return f"{command}, then put {PLACEHOLDER} first on the PATH"
    return command
