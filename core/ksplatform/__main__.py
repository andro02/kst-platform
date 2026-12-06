"""Command line: `python -m ksplatform catalogue [--json]`.

Lists the available analyses grouped by the question they answer, with
their inputs, output and parameters.
"""

from __future__ import annotations

import argparse
import json
import sys

from .analyses import catalogue


def _print_text(groups: list[dict]) -> None:
    for group in groups:
        print(f"== {group['description']} ({group['category']})")
        for analysis in group["analyses"]:
            print(f"\n  {analysis['id']}  [{analysis['package']}::{analysis['function']}]")
            print(f"    {analysis['description']}")
            inputs = ", ".join(f"{i['name']} ({i['kind']})" for i in analysis["inputs"])
            print(f"    inputs: {inputs}")
            print(f"    output: {analysis['output']['kind']}")
            for parameter in analysis["parameters"]:
                print(f"    parameter {parameter['name']} ({parameter['type']}, default {parameter['default']!r}):")
                print(f"      {parameter['description']}")
                for choice in parameter["choices"]:
                    print(f"        {choice['value']!r}: {choice['label']}")
        print()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m ksplatform")
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("catalogue", help="list the analyses by step, with descriptions")
    listing.add_argument("--json", action="store_true", help="print JSON instead of text")
    args = parser.parse_args(argv)

    if args.command == "catalogue":
        groups = catalogue()
        if args.json:
            json.dump(groups, sys.stdout, indent=2, ensure_ascii=False)
            print()
        else:
            _print_text(groups)


if __name__ == "__main__":
    main()
