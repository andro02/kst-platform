from ..runners import RScriptRunner
from ._base import Analysis

ANALYSIS = Analysis(
    id="daks.relation",
    category="build_structure",
    package="DAKS",
    function="state2imp",
    description=(
        "Derives the prerequisite relation of a knowledge structure with DAKS: a is a "
        "prerequisite of b when every state that contains b also contains a. The reverse of "
        "building a space from a relation; for a structure from an expert or the knowledge "
        "graph, this gives a relation to compare or to analyse further."
    ),
    runner=RScriptRunner("daks_relation.R"),
    inputs={"structure": "knowledge_structure"},
    output_kind="prerequisite_relation",
)
