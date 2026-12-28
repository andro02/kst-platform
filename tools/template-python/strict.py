"""An example analysis: strict.py <input.json> <output.json>.

Input:  responses {"items", "matrix"}, params {"tolerance"}
Result: items, pairs; (a, b) means a is a prerequisite of b
"""

import json
import platform
import sys


def strict(responses: dict, tolerance: float) -> dict:
    items, rows = responses["items"], responses["matrix"]
    pairs = []
    for a, item_a in enumerate(items):
        for b, item_b in enumerate(items):
            broken = sum(1 for row in rows if row[b] == 1 and row[a] == 0)
            if a != b and broken <= tolerance * len(rows):
                pairs.append([item_a, item_b])
    return {"items": items, "pairs": pairs, "relation_form": "as_given"}


def main() -> None:
    given, written = sys.argv[1:]
    try:
        with open(given, encoding="utf-8") as file:
            payload = json.load(file)
        answer = {
            "status": "ok",
            "result": strict(payload["responses"], payload["params"]["tolerance"]),
            # provenance: the language and the version of every package the result depends on
            "environment": {"python_version": platform.python_version(), "packages": {"example": "1.0"}},
        }
    except Exception as error:      # the person reads this text, so say what is wrong with the data
        answer = {"status": "error", "error": str(error)}
    with open(written, "w", encoding="utf-8") as file:
        json.dump(answer, file)


if __name__ == "__main__":
    main()
