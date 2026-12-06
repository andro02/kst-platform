"""Knowledge space from a relation with the Python package learning_spaces."""

from ..runners import PythonRunner
from ..structures import PrerequisiteRelation
from ._base import Analysis


def learning_spaces_space(payload: dict) -> dict:
    """Result in the same form as kst.space.

    imp2state silently returns wrong states when given only direct links
    (e.g. {b, c} without a for a -> b -> c), so the relation is closed first.
    """
    from learning_spaces.kst import imp2state

    relation = PrerequisiteRelation.from_payload(payload["relation"])
    items = relation.items
    index = {item: position for position, item in enumerate(items)}
    implications = sorted((index[a], index[b]) for a, b in relation.transitive_closure())

    rows = {tuple(int(value) for value in row) for row in imp2state(implications, len(items))}
    states = sorted(rows, key=lambda row: (sum(row), tuple(-value for value in row)))
    return {"items": items, "states": [list(row) for row in states]}


ANALYSIS = Analysis(
    id="learning_spaces.space",
    category="build_structure",
    package="learning_spaces",
    function="imp2state",
    description=(
        "Builds the knowledge space spanned by a prerequisite relation, in Python "
        "(learning_spaces). Gives the same states as kst.space and daks.space."
    ),
    runner=PythonRunner(learning_spaces_space, packages=("learning_spaces", "numpy")),
    inputs={"relation": "prerequisite_relation"},
    output_kind="knowledge_structure",
)
