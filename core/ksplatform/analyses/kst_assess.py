from ..runners import RScriptRunner
from ._base import Analysis

ANALYSIS = Analysis(
    id="kst.assess",
    category="assessment",
    package="kst",
    function="kassess",
    description=(
        "Deterministic assessment: assigns every respondent a knowledge state and lists "
        "what they can learn next (outer fringe) and what they learned last (inner fringe)."
    ),
    runner=RScriptRunner("kst_assess.R"),
    inputs={"structure": "knowledge_structure", "responses": "responses"},
    output_kind="assessment",
)
