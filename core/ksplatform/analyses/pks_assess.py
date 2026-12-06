from ..runners import RScriptRunner
from ._base import Analysis
from ._parameters import Choice, Parameter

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
    parameters=(
        Parameter(
            name="method",
            type="string",
            description="How the model parameters are estimated.",
            default="ML",
            choices=(
                Choice("ML", "maximum likelihood (EM algorithm)"),
                Choice("MD", "minimum discrepancy: fewest expected careless errors and lucky guesses"),
                Choice("MDML", "minimum discrepancy maximum likelihood"),
            ),
        ),
    ),
)
