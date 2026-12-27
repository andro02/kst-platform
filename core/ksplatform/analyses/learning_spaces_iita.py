"""IITA from the Python package learning_spaces (a port of DAKS)."""

from ..runners import PythonRunner
from ._base import Analysis
from ._shared_parameters import IITA_VERSION


def learning_spaces_iita(payload: dict) -> dict:
    """Result in the same form as daks.iita.

    learning_spaces refers to items by column index and reports (i, j) when
    i is a prerequisite of j, the platform's direction. It calls sys.exit()
    on bad input, so the input is checked here first.
    """
    import pandas as pd
    from learning_spaces.kst import iita

    items = payload["responses"]["items"]
    if len(items) < 2:
        raise ValueError("IITA needs at least two items.")
    frame = pd.DataFrame(payload["responses"]["matrix"], columns=items)

    try:
        fit = iita(frame, v=payload["params"]["version"])
    except SystemExit as refusal:
        raise ValueError(_explained(str(refusal), frame)) from refusal
    pairs = sorted((int(i), int(j)) for i, j in fit["implications"] if i != j)
    return {
        "items": items,
        "pairs": [[items[i], items[j]] for i, j in pairs],
        "relation_form": "transitive_closure",
        "diff": [float(value) for value in fit["diff"]],
        "error_rate": float(fit["error.rate"]),
        # learning_spaces counts from 0; reported from 1 like DAKS, so both compare directly
        "selection_set_index": int(fit["selection.set.index"]) + 1,
    }


def _explained(refusal: str, frame) -> str:
    """What the package's refusal really means (the same as DAKS's, see r/daks_iita.R)."""
    if "solved at least once" not in refusal:
        return refusal
    unsolved = [item for item in frame if not frame[item].any()]
    if unsolved:
        return f"IITA needs every item solved at least once; nobody solved {', '.join(unsolved)}."
    all_others = [item for item in frame if (frame[frame[item] == 1] == 1).all(axis=None)]
    return (f"IITA cannot use these responses: everyone who solved {', '.join(all_others)} solved all the other items "
            "too, so there are no exceptions to estimate errors from. More students, or item tree analysis (pks.ita), "
            "can help.")


ANALYSIS = Analysis(
    id="learning_spaces.iita",
    category="derive_structure",
    package="learning_spaces",
    function="iita",
    description=(
        "Inductive item tree analysis in Python (learning_spaces, a port of DAKS): derives a "
        "prerequisite relation from response data. Gives the same result as daks.iita."
    ),
    runner=PythonRunner(learning_spaces_iita, packages=("learning_spaces", "numpy", "pandas")),
    inputs={"responses": "responses"},
    output_kind="prerequisite_relation",
    parameters=(IITA_VERSION,),
)
