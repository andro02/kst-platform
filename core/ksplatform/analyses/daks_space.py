from ..runners import RScriptRunner
from ._base import Analysis

ANALYSIS = Analysis(
    id="daks.space",
    category="build_structure",
    package="DAKS",
    function="imp2state",
    description=(
        "Builds the knowledge space spanned by a prerequisite relation, with DAKS. "
        "Gives the same states as kst.space and learning_spaces.space."
    ),
    runner=RScriptRunner("daks_space.R"),
    inputs={"relation": "prerequisite_relation"},
    output_kind="knowledge_structure",
)
