"""The one command that installs the pinned tools of a project (trial T022, E43-1).

`celian doctor` prints it for the missing tools that tests/tools/install.sh of
a render installs, those marked `pinned: true` in
apps/plugin/data/prerequisites.yaml: on Linux and macOS, amd64 and arm64, at the
version that script pins, each archive checked against its SHA-256 before it
is opened. Before there is a project, doctor names the script of the golden
repo of the clone of CELIAN; `celian check` names the script of the project.
Nothing here runs it: doctor starts no process, and the closed table of
toolrun.py is unchanged.

The folder of the tools is CELIAN_TOOLS_DIR, which the launcher of the plugin
sets to `${CLAUDE_PLUGIN_DATA}/tools` and puts first on the PATH of the CLI,
so that toolrun.clean_path keeps it (an absolute folder that exists, outside
the project) and `task`, `pre-commit` and the controls they run find the
pinned versions before any other.

The skills run the line as it is (S43-4), so there is no command without a
valid folder, and none whose script or folder would cut the line or hide part
of it (S43-2): a path is printable when it is absolute and holds no character
of category Cc (U+0000 to U+001F, U+007F to U+009F) and neither U+2028 nor
U+2029, which "str.splitlines" takes for line boundaries with "\\x85 Next Line
(C1 Control Code)", "\\u2028 Line Separator" and "\\u2029 Paragraph Separator"
(<https://docs.python.org/3/library/stdtypes.html#str.splitlines>, read on
2026-12-07). Nor a character of category Cf, the format characters, as
answer_form.py refuses in an answer (S39-1): it cuts no line, but the marks
of bidirectional text and the spaces of zero width can hide part of one on
screen (E44-4). "Cf | Format | a format control character"
(<https://www.unicode.org/reports/tr44/>, table 12, Unicode 18.0.0, read on
2026-12-14).
Letters beyond ASCII pass: a clone under "Développement" keeps its line. The
launcher refuses the same characters in CLAUDE_PLUGIN_DATA, Cf excepted: Bash
3.2 cannot tell that category without a table, and the CLI refuses it after.

The paths are quoted by shlex.quote alone, as update.py does: the line is
printed for a person or an agent to run, never run here.
"""

from __future__ import annotations

import os
import shlex
import unicodedata
from collections.abc import Sequence
from pathlib import Path

from celian.validate import REPO_ROOT

SCRIPT = Path("tests") / "tools" / "install.sh"
GOLDEN = REPO_ROOT / "golden" / "saas-b2b"
# What a line `missing:` says for such a tool, in place of its link.
PINNED_NOTE = "the install line below, at the version the project pins"
LINE_SEPARATORS = frozenset("\u2028\u2029")
# Control (Cc) and format (Cf) characters (E44-4).
REFUSED_CATEGORIES = frozenset({"Cc", "Cf"})


def is_printable_path(value: str) -> bool:
    """True for an absolute path with no character of category Cc or Cf and no U+2028 or U+2029."""
    return value.startswith("/") and not any(
        char in LINE_SEPARATORS or unicodedata.category(char) in REFUSED_CATEGORIES for char in value
    )


def tools_dir() -> str | None:
    """CELIAN_TOOLS_DIR, or None when it is unset or not a printable path."""
    value = os.environ.get("CELIAN_TOOLS_DIR", "")
    return value if is_printable_path(value) else None


def install_command(root: Path, tools: Sequence[str]) -> str | None:
    """`bash <script> <folder> <tool>...` with the script of ROOT.

    None without a tool, a script, a printable folder of the tools, or when
    the path of the script is not printable.
    """
    script = root / SCRIPT
    folder = tools_dir()
    if not tools or folder is None or not is_printable_path(str(script)) or not script.is_file():
        return None
    return " ".join(("bash", shlex.quote(str(script)), shlex.quote(folder), *map(shlex.quote, tools)))
