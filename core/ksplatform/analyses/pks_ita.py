from ..runners import RScriptRunner
from ._base import Analysis
from ._parameters import Choice, Parameter

ANALYSIS = Analysis(
    id="pks.ita",
    category="derive_structure",
    package="pks",
    function="ita",
    description=(
        "Item tree analysis: derives a prerequisite relation from response data by counting "
        "counterexamples. A link a -> b is accepted when at most L respondents solved b "
        "without solving a. A different method from IITA: it does not model careless "
        "errors or lucky guesses, and the threshold L is chosen to fit the data."
    ),
    runner=RScriptRunner("pks_ita.R"),
    inputs={"responses": "responses"},
    output_kind="prerequisite_relation",
    parameters=(
        Parameter(
            name="threshold",
            type="integer",
            description=(
                "Threshold L: the most counterexamples a link may have. Leave it out to let "
                "the method choose L; a given L must give a transitive relation."
            ),
            minimum=0,
        ),
        Parameter(
            name="search",
            type="string",
            description="How L is chosen when no threshold is given.",
            default="local",
            choices=(
                Choice("local", "stop at the first L after which the fit gets worse"),
                Choice("global", "try every L that gives a transitive relation"),
            ),
        ),
    ),
)
