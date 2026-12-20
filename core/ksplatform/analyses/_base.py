"""What an analysis is and what running one produces."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from ..kinds import KINDS
from ..runners import Runner
from ._parameters import Parameter


#: The question a user is answering with an analysis. Several packages can
#: offer the same category; the interface groups analyses by it so the user
#: picks a question first and a package second.
CATEGORIES = {
    "derive_structure": "Derive a structure from response data",
    "build_structure": "Build or transform a structure",
    "structure_properties": "Inspect properties of a structure",
    "data_fit": "Check how well a structure fits response data",
    "assessment": "Assess respondents",
    "simulation": "Simulate data",
}


@dataclass(frozen=True)
class Analysis:
    """One function of one package, made available on the platform.

    `inputs` maps each input name to the input kind it accepts, e.g.
    {"responses": "responses"} or {"relation": "prerequisite_relation"}.
    `output_kind` names what the result is, so later steps (display,
    export to the knowledge graph, chaining) can rely on it.
    `parameters` describes every parameter the analysis accepts.
    """

    id: str
    category: str
    package: str
    function: str
    description: str
    runner: Runner
    inputs: dict[str, str]
    output_kind: str
    parameters: tuple[Parameter, ...] = ()

    def __post_init__(self) -> None:
        if self.category not in CATEGORIES:
            raise ValueError(f"{self.id}: unknown category '{self.category}'. Known: {', '.join(CATEGORIES)}")
        for kind in [*self.inputs.values(), self.output_kind]:
            if kind not in KINDS:
                raise ValueError(f"{self.id}: kind '{kind}' has no description in ksplatform.kinds.KINDS")
        names = [parameter.name for parameter in self.parameters]
        if len(set(names)) != len(names):
            raise ValueError(f"{self.id}: duplicate parameter names")

    @property
    def default_params(self) -> dict:
        return {p.name: p.default for p in self.parameters if p.default is not None}

    def parameters_schema(self) -> dict:
        """JSON Schema of the parameters (used for MCP and form validation)."""
        return {
            "type": "object",
            "properties": {p.name: p.json_schema() for p in self.parameters},
            "required": [p.name for p in self.parameters if p.required],
            "additionalProperties": False,
        }

    def describe(self) -> dict:
        """Everything a user (or an interface) needs to choose this analysis."""
        return {
            "id": self.id,
            "category": self.category,
            "package": self.package,
            "function": self.function,
            "description": self.description,
            "inputs": [{"name": name, "kind": kind, "description": KINDS[kind]} for name, kind in self.inputs.items()],
            "output": {"kind": self.output_kind, "description": KINDS[self.output_kind]},
            "parameters": [p.describe() for p in self.parameters],
            "parameters_schema": self.parameters_schema(),
        }


@dataclass
class AnalysisRun:
    """The result of a run plus everything needed to reproduce it."""

    analysis_id: str
    package: str
    function: str
    output_kind: str
    params: dict
    #: input name -> content hash of the exact input used
    input_hashes: dict[str, str]
    started_at: str
    finished_at: str
    environment: dict
    result: dict

    def to_dict(self) -> dict:
        return asdict(self)
