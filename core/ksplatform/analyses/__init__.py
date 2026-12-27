"""Available analyses: one module per analysis, discovered automatically.

See docs/adding-an-analysis.md.
"""

from ._base import CATEGORIES, Analysis, AnalysisRun
from ._parameters import Choice, Parameter, ParameterError
from ._registry import catalogue, get_analysis, list_analyses, run_analysis, tool_problems

__all__ = [
    "CATEGORIES",
    "Analysis",
    "AnalysisRun",
    "Choice",
    "Parameter",
    "ParameterError",
    "catalogue",
    "get_analysis",
    "list_analyses",
    "run_analysis",
    "tool_problems",
]
