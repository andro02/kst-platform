from ..runners import RScriptRunner
from ._base import Analysis

ANALYSIS = Analysis(
    id="pks.assess",
    category="assessment",
    package="pks",
    function="predict.blim",
    description=(
        "Probabilistic assessment with a basic local independence model: assigns every "
        "respondent the most probable knowledge state, with its probability, and lists "
        "what they can learn next (outer fringe) and what they learned last (inner fringe)."
    ),
    runner=RScriptRunner("pks_assess.R"),
    inputs={"structure": "knowledge_structure", "responses": "responses"},
    output_kind="assessment",
    # method: how the BLIM is estimated, "ML", "MD" or "MDML"
    default_params={"method": "ML"},
)
