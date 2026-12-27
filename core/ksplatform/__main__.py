"""Command line.

  python -m ksplatform catalogue [--json]
      the analyses grouped by step, with inputs, output and parameters
  python -m ksplatform check PIPELINE.json --data responses=FILE.csv
      check a pipeline without running it, and list what could come next
  python -m ksplatform run PIPELINE.json --data responses=FILE.csv [--out RUN.json]
      check a pipeline, then run all its steps
  python -m ksplatform tool http://localhost:9000
      ask a tool what it offers and check that the platform can use it (tools/README.md)

A data input is a CSV of responses or of a Q-matrix (first column headed "item"), or a JSON structure in the platform's
payload form (`items` + `pairs` for a relation, `items` + `states` for a
knowledge structure), e.g. exported from the knowledge graph.
"""

from __future__ import annotations

import argparse
import json
import sys

from pathlib import Path

from .analyses import catalogue
from .analyses._tools import ask
from .datasets import ResponseDataset
from .importing import import_q_matrix, is_q_matrix
from .inputs import AnalysisInput
from .pipelines import PipelineError, PipelineStepError, next_options, run_pipeline, validate
from .structures import KnowledgeStructure, PrerequisiteRelation


def _load_data(items: list[str]) -> dict[str, AnalysisInput]:
    data = {}
    for item in items:
        name, sep, path = item.partition("=")
        if not sep or not name:
            raise SystemExit(f"--data expects name=path, got {item!r}")
        file = Path(path)
        if file.suffix.lower() == ".csv":
            raw = file.read_bytes()
            data[name] = import_q_matrix(raw)[0] if is_q_matrix(raw) else ResponseDataset.from_csv_file(file)
        else:
            payload = json.loads(file.read_text(encoding="utf-8"))
            cls = KnowledgeStructure if "states" in payload else PrerequisiteRelation
            data[name] = cls.from_payload(payload)
    return data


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
    checking = commands.add_parser("tool", help="ask a tool what it offers and check it")
    checking.add_argument("url", help="the tool's address")
    for command, text in (("check", "check a pipeline without running it"), ("run", "check and run a pipeline")):
        sub = commands.add_parser(command, help=text)
        sub.add_argument("pipeline", type=Path, help="pipeline JSON file")
        sub.add_argument("--data", action="append", default=[], help="data input name=path (CSV or JSON)")
        if command == "run":
            sub.add_argument("--out", type=Path, help="write the full run (all steps, provenance) as JSON")
    args = parser.parse_args(argv)

    if args.command == "catalogue":
        groups = catalogue()
        if args.json:
            json.dump(groups, sys.stdout, indent=2, ensure_ascii=False)
            print()
        else:
            _print_text(groups)
        return

    if args.command == "tool":
        tool = ask(args.url.rstrip("/"))
        for analysis in tool.analyses:
            takes = ", ".join(f"{name} ({kind})" for name, kind in analysis.inputs.items())
            print(f"ok: {analysis.id}: {takes} -> {analysis.output_kind}")
        for problem in tool.problems:
            print(f"problem: {problem}")
        raise SystemExit(1 if tool.problems else 0)

    spec = json.loads(args.pipeline.read_text(encoding="utf-8"))
    data = _load_data(args.data)
    data_kinds = {name: value.kind for name, value in data.items()}

    if args.command == "check":
        problems = validate(spec, data_kinds)
        for problem in problems:
            print(f"problem: {problem}")
        if not problems:
            print(f"ok: {len(spec['steps'])} steps can run")
            options = next_options(spec["steps"], data_kinds)
            print("could come next: " + ", ".join(option["analysis"] for option in options))
        raise SystemExit(1 if problems else 0)

    try:
        pipeline_run = run_pipeline(spec, data)
    except PipelineError as error:
        raise SystemExit(str(error)) from error
    except PipelineStepError as error:
        raise SystemExit(f"{error} (finished before it: {', '.join(error.completed) or 'none'})") from error
    for step_id, run in pipeline_run.steps.items():
        print(f"{step_id}: {run.analysis_id} ({run.package} {run.environment['packages'].get(run.package, '')}) -> {run.output_kind}")
    if args.out:
        args.out.write_text(json.dumps(pipeline_run.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
