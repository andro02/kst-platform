"""Discovers analyses and runs them.

Every module in this package whose name does not start with "_" and that
defines a module-level `ANALYSIS` is registered automatically. Adding an
analysis means adding a module; no existing file is edited. Tools in their
own containers add theirs without any file here (see _tools.py).
"""

from __future__ import annotations

import importlib
import pkgutil
import platform
from datetime import datetime, timezone
from functools import cache

from ..inputs import AnalysisInput
from ._base import CATEGORIES, Analysis, AnalysisRun
from ._parameters import resolve
from ._tools import tools


@cache
def _discover() -> dict[str, Analysis]:
    package = importlib.import_module(__package__)
    found: dict[str, Analysis] = {}
    for module_info in pkgutil.iter_modules(package.__path__):
        if module_info.name.startswith("_"):
            continue
        module = importlib.import_module(f"{__package__}.{module_info.name}")
        analysis = getattr(module, "ANALYSIS", None)
        if not isinstance(analysis, Analysis):
            continue
        if analysis.id in found:
            raise RuntimeError(f"Duplicate analysis id: {analysis.id}")
        found[analysis.id] = analysis
    return found


def _all() -> dict[str, Analysis]:
    """The analyses in this package and those of the tools; the platform's own come first."""
    found = dict(_discover())
    for tool in tools():
        for analysis in tool.analyses:
            found.setdefault(analysis.id, analysis)
    return found


def tool_problems() -> list[str]:
    """Why tools, or some of their analyses, are missing from the catalogue."""
    problems, taken = [], set(_discover())
    for tool in tools():
        problems.extend(tool.problems)
        for analysis in tool.analyses:
            if analysis.id in taken:
                problems.append(f"{tool.name}: {analysis.id} is left out, because there already is an analysis with that id.")
            taken.add(analysis.id)
    return problems


def list_analyses(category: str | None = None) -> list[Analysis]:
    """All analyses, or only those answering one category of question."""
    analyses = sorted(_all().values(), key=lambda analysis: analysis.id)
    if category is not None:
        analyses = [analysis for analysis in analyses if analysis.category == category]
    return analyses


def get_analysis(analysis_id: str) -> Analysis:
    known = _all()
    if analysis_id in known:
        return known[analysis_id]
    message = f"Unknown analysis: {analysis_id}. Available: {', '.join(sorted(known))}"
    raise ValueError(" ".join([message + ("." if tool_problems() else ""), *tool_problems()]))


def catalogue() -> list[dict]:
    """Analyses grouped by the question they answer, with full descriptions.

    This is the list a user picks from for every step of a workflow: first the
    question (category), then the package and function that answers it.
    """
    return [
        {
            "category": category,
            "description": description,
            "analyses": [analysis.describe() for analysis in list_analyses(category)],
        }
        for category, description in CATEGORIES.items()
        if list_analyses(category)
    ]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def run_analysis(analysis_id: str, inputs: dict[str, AnalysisInput], params: dict | None = None) -> AnalysisRun:
    """Run an analysis on named inputs, e.g. {"responses": dataset}."""
    analysis = get_analysis(analysis_id)

    if set(inputs) != set(analysis.inputs):
        raise ValueError(f"{analysis.id} expects inputs {sorted(analysis.inputs)}, got {sorted(inputs)}.")
    for name, expected_kind in analysis.inputs.items():
        if inputs[name].kind != expected_kind:
            raise ValueError(f"Input '{name}' must be of kind '{expected_kind}', got '{inputs[name].kind}'.")

    effective_params = resolve(analysis.parameters, params)
    payload = {name: value.to_payload() for name, value in inputs.items()}
    payload["params"] = effective_params

    started_at = _now()
    output = analysis.runner.run(payload)
    finished_at = _now()

    return AnalysisRun(
        analysis_id=analysis.id,
        package=analysis.package,
        function=analysis.function,
        output_kind=analysis.output_kind,
        params=effective_params,
        input_hashes={name: value.content_hash for name, value in inputs.items()},
        started_at=started_at,
        finished_at=finished_at,
        environment={"platform_python": platform.python_version(), **output.environment},
        result=output.result,
    )
