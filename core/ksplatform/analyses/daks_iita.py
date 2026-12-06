from ..runners import RScriptRunner
from ._base import Analysis
from ._shared_parameters import IITA_VERSION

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
    parameters=(IITA_VERSION,),
)
