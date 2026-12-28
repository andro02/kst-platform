"""The Python package learning_spaces: analyses.py iita|space <input.json> <output.json>.

Results have the same form as those of daks.iita and kst.space, so they can be compared
directly. learning_spaces calls sys.exit() on bad input; main() reports that as an error.
"""

import json
import platform
import sys
from importlib.metadata import version


def iita(payload: dict) -> dict:
    """learning_spaces refers to items by column index and reports (i, j) when i is a
    prerequisite of j, the platform's direction."""
    import pandas as pd
    from learning_spaces.kst import iita as fit_iita

    items = payload["responses"]["items"]
    if len(items) < 2:
        raise ValueError("IITA needs at least two items.")
    frame = pd.DataFrame(payload["responses"]["matrix"], columns=items)

    try:
        fit = fit_iita(frame, v=payload["params"]["version"])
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
    """What the package's refusal really means (the same as DAKS's, see ../daks/iita.R)."""
    if "solved at least once" not in refusal:
        return refusal
    unsolved = [item for item in frame if not frame[item].any()]
    if unsolved:
        return f"IITA needs every item solved at least once; nobody solved {', '.join(unsolved)}."
    all_others = [item for item in frame if (frame[frame[item] == 1] == 1).all(axis=None)]
    return (f"IITA cannot use these responses: everyone who solved {', '.join(all_others)} solved all the other items "
            "too, so there are no exceptions to estimate errors from. More students, or item tree analysis (pks.ita), "
            "can help.")


def space(payload: dict) -> dict:
    """imp2state silently returns wrong states when given only direct links (e.g. {b, c}
    without a for a -> b -> c), so the relation is closed first."""
    from learning_spaces.kst import imp2state

    items = payload["relation"]["items"]
    index = {item: position for position, item in enumerate(items)}
    implications = sorted(_closure({(index[a], index[b]) for a, b in payload["relation"]["pairs"]}))

    rows = {tuple(int(value) for value in row) for row in imp2state(implications, len(items))}
    states = sorted(rows, key=lambda row: (sum(row), tuple(-value for value in row)))
    return {"items": items, "states": [list(row) for row in states]}


def _closure(pairs: set) -> set:
    """Transitive closure, without reflexive pairs."""
    closed = set(pairs)
    while True:
        more = {(a, d) for a, b in closed for c, d in closed if b == c} - closed
        if not more:
            return {(a, b) for a, b in closed if a != b}
        closed |= more


#: analysis -> function, packages whose versions belong to the provenance of its results
ANALYSES = {"iita": (iita, ("learning_spaces", "numpy", "pandas")), "space": (space, ("learning_spaces", "numpy"))}


def main() -> None:
    name, given, written = sys.argv[1:]
    function, packages = ANALYSES[name]
    try:
        with open(given, encoding="utf-8") as file:
            payload = json.load(file)
        answer = {
            "status": "ok",
            "result": function(payload),
            "environment": {"python_version": platform.python_version(), "packages": {p: version(p) for p in packages}},
        }
    except (Exception, SystemExit) as error:
        answer = {"status": "error", "error": str(error)}
    with open(written, "w", encoding="utf-8") as file:
        json.dump(answer, file)


if __name__ == "__main__":
    main()
