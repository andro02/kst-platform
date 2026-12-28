"""Pipelines: several analyses chosen up front and run in order.

A pipeline is a list of steps. Each step names an analysis, its parameters
and where each of its inputs comes from: a data input given when the
pipeline runs (`"data.<name>"`, e.g. uploaded responses) or the output of an
earlier step (the step's id). The whole pipeline is checked before anything
runs, and `next_options` tells an interface which analyses can be added at
any point, so it only offers combinations that can run.

A pipeline is plain JSON, so it can come from the interface, an HTTP API or
an MCP client:

    {"steps": [
      {"id": "derive", "analysis": "daks.iita", "params": {"version": 2},
       "inputs": {"responses": "data.responses"}},
      {"id": "space", "analysis": "kst.space", "inputs": {"relation": "derive"}},
      {"id": "fit", "analysis": "kst.validate",
       "inputs": {"structure": "space", "responses": "data.responses"}}
    ]}
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from .analyses import AnalysisRun, ParameterError, get_analysis, list_analyses, run_analysis
from .analyses._parameters import resolve
from .inputs import AnalysisInput
from .structures import KnowledgeStructure, PrerequisiteRelation

DATA_PREFIX = "data."

#: Output kinds that can feed a later step, and the input class built from
#: the output. A new chainable kind is a new entry here.
CHAINABLE = {cls.kind: cls for cls in (PrerequisiteRelation, KnowledgeStructure)}


class PipelineError(ValueError):
    """The pipeline cannot run as described; nothing was run."""


class PipelineStepError(RuntimeError):
    """A step failed while running; `completed` holds the steps that finished."""

    def __init__(self, step_id: str, error: Exception, completed: dict[str, AnalysisRun]) -> None:
        super().__init__(f"Step '{step_id}' failed: {error}")
        self.step_id = step_id
        self.error = error
        self.completed = completed


@dataclass
class PipelineRun:
    spec: dict
    #: step id -> run, in the order of the steps
    steps: dict[str, AnalysisRun] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"spec": self.spec, "steps": {step_id: run.to_dict() for step_id, run in self.steps.items()}}


def _source_kinds(steps: list[dict], data_kinds: dict[str, str]) -> dict[str, str]:
    """Every source available after `steps`: "data.<name>" or a step id -> its kind."""
    kinds = {DATA_PREFIX + name: kind for name, kind in data_kinds.items()}
    for step in steps:
        kinds[step["id"]] = get_analysis(step["analysis"]).output_kind
    return kinds


def validate(spec: dict, data_kinds: dict[str, str]) -> list[str]:
    """Check a whole pipeline against the data it will get.

    `data_kinds` maps each data input name to its kind, e.g. {"responses": "responses"}.
    Returns the list of problems; an empty list means the pipeline can run.
    """
    problems: list[str] = []
    steps = spec.get("steps")
    if not isinstance(steps, list) or not steps:
        return ["The pipeline needs a non-empty list of steps."]

    available = {DATA_PREFIX + name: kind for name, kind in data_kinds.items()}
    seen: set[str] = set()
    for position, step in enumerate(steps, start=1):
        step_id = step.get("id")
        label = f"Step {position} ({step_id or 'no id'})"
        if not step_id or not isinstance(step_id, str) or step_id.startswith(DATA_PREFIX):
            problems.append(f"{label}: needs an id that does not start with '{DATA_PREFIX}'.")
            continue
        if step_id in seen:
            problems.append(f"{label}: id '{step_id}' is used twice.")
            continue
        seen.add(step_id)

        try:
            analysis = get_analysis(step.get("analysis", ""))
        except ValueError as error:
            problems.append(f"{label}: {error}")
            continue

        try:
            resolve(analysis.parameters, step.get("params"))
        except ParameterError as error:
            problems.append(f"{label}: {error}")

        bound = step.get("inputs") or {}
        missing = set(analysis.inputs) - set(bound)
        extra = set(bound) - set(analysis.inputs)
        if missing:
            problems.append(f"{label}: {analysis.id} needs input(s) {', '.join(sorted(missing))}.")
        if extra:
            problems.append(f"{label}: {analysis.id} has no input(s) {', '.join(sorted(extra))}.")

        for name, source in bound.items():
            if name not in analysis.inputs:
                continue
            expected = analysis.inputs[name]
            if source not in available:
                where = "data input" if str(source).startswith(DATA_PREFIX) else "earlier step"
                problems.append(f"{label}: input '{name}' comes from '{source}', which is no {where}.")
            elif available[source] != expected:
                problems.append(
                    f"{label}: input '{name}' needs {expected}, but '{source}' gives {available[source]}."
                )
            elif not source.startswith(DATA_PREFIX) and expected not in CHAINABLE:
                problems.append(f"{label}: the output of '{source}' ({expected}) cannot be passed to another step.")

        available[step_id] = analysis.output_kind
    return problems


def repeated_steps(spec: dict) -> list[str]:
    """Steps that only repeat an earlier one: the same analysis, parameters and inputs.

    They do no harm, so they are not problems; the result is simply the same. A step
    on the output of a repeated step repeats too. For pipelines that `validate` accepts.
    """
    warnings: list[str] = []
    first: dict[str, tuple[int, str]] = {}        # what a step does -> the first step that does it
    same_as: dict[str, str] = {}                  # step id -> id of the first step like it
    for position, step in enumerate(spec.get("steps") or [], start=1):
        try:
            params = resolve(get_analysis(step["analysis"]).parameters, step.get("params"))
        except (KeyError, ValueError):            # not valid; validate() says why
            continue
        inputs = {name: same_as.get(source, source) for name, source in (step.get("inputs") or {}).items()}
        does = json.dumps([step["analysis"], params, inputs], sort_keys=True, default=str)
        if does in first:
            earlier, same_as[step["id"]] = first[does]
            warnings.append(f"Steps {earlier} and {position} are the same: {step['analysis']} with the same inputs and "
                            "parameters, so they give the same result.")
        else:
            first[does] = (position, step["id"])
    return warnings


def next_options(steps: list[dict], data_kinds: dict[str, str]) -> list[dict]:
    """Analyses that can be added after `steps`, with the sources for each input.

    Only analyses whose every input can be fed are returned, so an interface
    built on this never offers a step that cannot run. Each option lists, per
    input, the sources of the right kind (latest first, as a sensible default).
    """
    sources = _source_kinds(steps, data_kinds)
    usable = {
        source: kind
        for source, kind in sources.items()
        if source.startswith(DATA_PREFIX) or kind in CHAINABLE
    }
    options = []
    for analysis in list_analyses():
        candidates = {
            name: [source for source, kind in reversed(usable.items()) if kind == expected]
            for name, expected in analysis.inputs.items()
        }
        if all(candidates.values()):
            options.append({"analysis": analysis.id, "category": analysis.category, "sources": candidates})
    return options


def run_pipeline(spec: dict, data: dict[str, AnalysisInput], on_step=None) -> PipelineRun:
    """Check the whole pipeline, then run its steps in order.

    `on_step(step_id, run)` is called after every finished step, e.g. to store it.
    """
    problems = validate(spec, {name: value.kind for name, value in data.items()})
    if problems:
        raise PipelineError("The pipeline cannot run:\n- " + "\n- ".join(problems))

    values: dict[str, AnalysisInput] = {DATA_PREFIX + name: value for name, value in data.items()}
    pipeline_run = PipelineRun(spec=spec)
    for step in spec["steps"]:
        inputs = {name: values[source] for name, source in step["inputs"].items()}
        try:
            run = run_analysis(step["analysis"], inputs, step.get("params"))
        except Exception as error:
            raise PipelineStepError(step["id"], error, dict(pipeline_run.steps)) from error
        pipeline_run.steps[step["id"]] = run
        if on_step:
            on_step(step["id"], run)
        if run.output_kind in CHAINABLE:
            values[step["id"]] = CHAINABLE[run.output_kind].from_payload(run.result)
    return pipeline_run


__all__ = [
    "CHAINABLE",
    "PipelineError",
    "PipelineRun",
    "PipelineStepError",
    "next_options",
    "run_pipeline",
    "validate",
]
