# shellcheck shell=bash
# Sourced by the controls of tests/static/, the target layers and tests/unit/,
# from the root of the project: `. tests/tools/need-tool.sh || exit 1`, then
# `need_tool <tool> <why>` before the first use of a tool.
#
# A missing tool is a fact of the machine, not a defect of the project. The
# message starts with "wrong tool: <tool>: expected ..., found none", the line
# that `celian check` reads to answer code 2, the environment, and to name the
# tool and its install command, and not code 3, the blueprint. A control that
# also holds a tool to a version writes the same line itself for a wrong
# version (S09, S38). Every control goes through this function: a test of the
# generator refuses its own "command -v" with a message of its own.

# need_tool <tool> <why>: returns when <tool> is on the PATH; otherwise prints
# the line on stderr and exits 1.
need_tool() {
  if ! command -v "$1" >/dev/null 2>&1; then
    printf 'wrong tool: %s: expected %s on the PATH, found none: %s\n' "$1" "$1" "$2" >&2
    exit 1
  fi
}
