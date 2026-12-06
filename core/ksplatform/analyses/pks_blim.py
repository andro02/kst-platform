from ..runners import RScriptRunner
from ._base import Analysis
from ._parameters import Choice, Parameter

ANALYSIS = Analysis(
    id="pks.blim",
    category="data_fit",
    package="pks",
    function="blim",
    description=(
        "Fits a basic local independence model: careless error and lucky guess "
        "probabilities per item, state probabilities, and model fit (G2, AIC, BIC)."
    ),
    runner=RScriptRunner("pks_blim.R"),
    inputs={"structure": "knowledge_structure", "responses": "responses"},
    output_kind="blim_fit",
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
