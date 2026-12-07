"""
    Lists the NegoLog components (agents, opponent models, loggers, pairing schemes) with their source file and the
    first paragraph of their docstring, i.e., the same text as the Web UI help tips. Your own modules can be added.
    Run it from the repository root.

    Examples:
        python .agents/skills/negolog/scripts/catalog.py                       # everything
        python .agents/skills/negolog/scripts/catalog.py --kind agents --search frequency
        python .agents/skills/negolog/scripts/catalog.py --extra my_agent my_models.frequency
        python .agents/skills/negolog/scripts/catalog.py --full HardHeaded     # whole docstring and references
"""
import argparse
import importlib
import inspect
import os
import sys

sys.path.insert(0, os.getcwd())

import nenv
from nenv import AbstractAgent, AbstractOpponentModel
from nenv.logger import AbstractLogger
from nenv.PairingScheme import AbstractPairingScheme

KINDS = {"agents": AbstractAgent, "models": AbstractOpponentModel, "loggers": AbstractLogger,
         "pairing": AbstractPairingScheme}
MODULES = ["agents", "opponent_models", "nenv.logger", "nenv.PairingScheme"]


def first_paragraph(cls) -> str:
    doc = inspect.cleandoc(cls.__doc__ or "")  # Own docstring only, as the Web UI does

    return " ".join(doc.split("\n\n")[0].split()).replace("**", "")


def collect(modules):
    found = {}

    for module_name in modules:
        module = importlib.import_module(module_name)

        for _, cls in inspect.getmembers(module, inspect.isclass):
            for kind, base in KINDS.items():
                if issubclass(cls, base) and cls is not base and not inspect.isabstract(cls):
                    found[cls.__name__] = (kind, cls)

    return found


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="List NegoLog components.")
    parser.add_argument("--kind", choices=list(KINDS), help="Only this kind")
    parser.add_argument("--search", help="Case-insensitive text to search in the names and docstrings")
    parser.add_argument("--extra", nargs="+", default=[], help="Your own modules to include (e.g., my_agent)")
    parser.add_argument("--full", help="Print the whole docstring of this class")
    args = parser.parse_args()

    components = collect(MODULES + args.extra)

    if args.full:
        kind, cls = components[args.full]
        print(f"{args.full} ({kind}) - {inspect.getsourcefile(cls)}\n")
        print(inspect.cleandoc(cls.__doc__ or "(no docstring)"))
        sys.exit(0)

    for kind in KINDS:
        if args.kind and kind != args.kind:
            continue

        rows = sorted((name, cls) for name, (k, cls) in components.items() if k == kind)
        lines = []

        for name, cls in rows:
            text = first_paragraph(cls)

            if args.search and args.search.lower() not in (name + " " + inspect.cleandoc(cls.__doc__ or "")).lower():
                continue

            path = os.path.relpath(inspect.getsourcefile(cls), os.getcwd()).replace("\\", "/")
            lines.append(f"- **{name}** (`{path}`): {text}")

        if lines:
            print(f"\n## {kind} ({len(lines)})\n")
            print("\n".join(lines))
