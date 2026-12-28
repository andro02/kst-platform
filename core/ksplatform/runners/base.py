"""The contract between analyses and the code that executes them."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


class AnalysisError(RuntimeError):
    """Raised when an analysis fails or reports an error."""


@dataclass(frozen=True)
class RunnerOutput:
    result: dict
    #: Language and package versions, recorded as provenance,
    #: e.g. {"r_version": "4.4.2", "packages": {"DAKS": "2.1.3"}}.
    environment: dict


class Runner(ABC):
    """Executes one analysis on a JSON-serialisable payload.

    Analyses only hold a runner, so a new way of running code never touches
    existing analyses. There is one now: ToolRunner (tool.py).
    """

    @abstractmethod
    def run(self, payload: dict) -> RunnerOutput: ...
