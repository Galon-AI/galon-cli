"""The ``galon`` command installed by ``pip install galon``.

    galon login              # opens the browser: sign in, choose the project, Allow (no key to copy)
    galon deploy ./dist      # a static folder (index.html at its root) to a private preview
    galon status djy_...     # a deploy and its steps
    galon emails send ...    # SDK commands: the key is read from GALON_API_KEY

One command, two command lines, no copy of either:

* the complete CLI, ``galon.cli_complete`` -- the very file ``sdks/cli/galon.py`` of the product tree (with
  ``galon.galon_connexion``, its browser sign-in), shipped in this package as is: login in the browser, deploy (a
  folder, a commit, list, logs), status, logs, env pull, promote, rollback, domain names, storage;
* the SDK command line, ``galon.cli`` (unchanged, ``galon.cli.main`` stays the SDK's entry point): the groups the
  complete CLI does not have (emails, jobs, builds, keys, webhooks, project, capabilities, usage, costs, limits,
  estimates, preparations) and the actions it does not have inside a shared group (``deploy env|status|promote|
  rollback``, ``domains get|verify``).

The choice is made from the two parsers themselves (``route``), never from a list kept here: a command added to either
command line is routed without touching this file. A shared command (``login``, ``deploy``, ``logs``, ``domains``) goes
to the complete CLI.
"""
from __future__ import annotations

import argparse
import sys
from typing import Dict, FrozenSet, Optional, Sequence

from . import cli as sdk_cli
from . import cli_complete as full_cli

#: Global options of the SDK command line (``galon --base-url URL emails ...``): they select it.
SDK_GLOBAL_OPTIONS = ("--base-url", "--project")
#: Global options of the complete CLI that take a value (``galon --api URL deploy ./dist``).
FULL_VALUE_OPTIONS = ("--api",)


def _commands(parser: argparse.ArgumentParser) -> Dict[str, Optional[FrozenSet[str]]]:
    """``{command: its actions, or None when it has none}`` read from an argparse parser."""
    found: Dict[str, Optional[FrozenSet[str]]] = {}
    for action in parser._actions:  # noqa: SLF001 -- argparse exposes sub-commands only this way
        if isinstance(action, argparse._SubParsersAction):  # noqa: SLF001
            for name, sub in action.choices.items():
                actions = None
                for inner in sub._actions:  # noqa: SLF001
                    if isinstance(inner, argparse._SubParsersAction):  # noqa: SLF001
                        actions = frozenset(inner.choices)
                found[name] = actions
    return found


FULL_COMMANDS = _commands(full_cli.parser())
SDK_COMMANDS = _commands(sdk_cli._parser())  # noqa: SLF001


def _words(argv: Sequence[str]):
    """The positional words of ``argv`` (options and the values of value options left out), or ``None`` when an SDK
    global option is present."""
    words = []
    skip = False
    for arg in argv:
        if skip:
            skip = False
            continue
        if any(arg == o or arg.startswith(o + "=") for o in SDK_GLOBAL_OPTIONS):
            return None
        if arg in FULL_VALUE_OPTIONS:
            skip = True
            continue
        if arg.startswith("-"):
            continue
        words.append(arg)
    return words


def route(argv: Sequence[str]) -> str:
    """``"full"`` (the complete CLI) or ``"sdk"`` (the SDK command line) for these arguments. PURE."""
    words = _words(argv)
    if words is None:
        return "sdk"
    if not words:
        return "full"                                     # --help, --version, or the usage of the complete CLI
    command = words[0]
    if command not in FULL_COMMANDS:
        return "sdk" if command in SDK_COMMANDS else "full"
    full_actions, sdk_actions = FULL_COMMANDS[command], SDK_COMMANDS.get(command)
    action = words[1] if len(words) > 1 else None
    if action is not None and full_actions is not None and action not in full_actions \
            and sdk_actions is not None and action in sdk_actions:
        return "sdk"
    return "full"


def sdk_only_help() -> str:
    """The lines added to ``galon --help``: what the SDK command line adds, read from the two parsers."""
    groups = sorted(c for c in SDK_COMMANDS if c not in FULL_COMMANDS)
    inside = []
    for command in sorted(c for c in SDK_COMMANDS if c in FULL_COMMANDS):
        full_actions, sdk_actions = FULL_COMMANDS[command], SDK_COMMANDS[command]
        if full_actions is not None and sdk_actions:
            extra = sorted(sdk_actions - full_actions)
            if extra:
                inside.append("%s %s" % (command, "|".join(extra)))
    lines = ["", "more commands (Galon SDK; the API key is read from GALON_API_KEY only, JSON output, "
                 "exit 2 without a key):", "  " + ", ".join(groups)]
    if inside:
        lines.append("  " + ", ".join(inside))
    lines.append("  galon <command> --help for the options of a command")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if route(args) == "sdk":
        return sdk_cli.main(args)
    code = full_cli.main(args)
    if args and args[0] in ("-h", "--help"):
        print(sdk_only_help())
    return code


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
