from ..runners import RScriptRunner
from ._base import Analysis
from ._parameters import Choice, Parameter

ANALYSIS = Analysis(
    id="daks.iita",
    category="derive_structure",
    package="DAKS",
    function="iita",
    description=(
        "Inductive item tree analysis: derives a prerequisite relation from response data. "
        "It builds candidate relations from the data and selects the one whose expected "
        "number of counterexamples is closest to the observed one."
    ),
    runner=RScriptRunner("daks_iita.R"),
    inputs={"responses": "responses"},
    output_kind="prerequisite_relation",
    parameters=(
        Parameter(
            name="version",
            type="integer",
            description="Which IITA algorithm to use.",
            default=2,
            choices=(
                Choice(1, "minimized corrected IITA"),
                Choice(2, "corrected IITA"),
                Choice(3, "original IITA"),
            ),
        ),
    ),
)
