"""Core of the KST platform: inputs, analyses and the runners that execute them.

This package does not depend on any web framework, so the same code can sit
behind Django, FastAPI or a command line.
"""

from .analyses import (
    CATEGORIES,
    Analysis,
    AnalysisRun,
    Choice,
    Parameter,
    ParameterError,
    catalogue,
    get_analysis,
    list_analyses,
    run_analysis,
)
from .datasets import DatasetError, ResponseDataset
from .importing import ImportedResponses, import_responses
from .runners import AnalysisError
from .structures import KnowledgeStructure, PrerequisiteRelation, StructureError

__all__ = [
    "CATEGORIES",
    "Analysis",
    "AnalysisError",
    "AnalysisRun",
    "Choice",
    "DatasetError",
    "ImportedResponses",
    "KnowledgeStructure",
    "Parameter",
    "ParameterError",
    "PrerequisiteRelation",
    "ResponseDataset",
    "StructureError",
    "catalogue",
    "get_analysis",
    "import_responses",
    "list_analyses",
    "run_analysis",
]
