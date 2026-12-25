"""Turns the graph's answers into what a person reads: measures with their names,
texts instead of ids, differences in words. Nothing here calls the graph."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Measure:
    key: str              # its name in the graph's answer
    title: str            # the column's heading
    form: str             # "percent", "decimal" or "count"
    meaning: str


# What the graph measures for each kind of structure it can compare (its GET /api/compare).
MEASURES = {
    "prerequisite_relation": (
        Measure("precision", "Precision", "percent", "how much of what the structure states the reference also states"),
        Measure("recall", "Recall", "percent", "how much of the reference the structure finds"),
        Measure("f1", "F1", "percent", "precision and recall in one number"),
        Measure("shd", "Differences", "count", "links that would have to change to make the two equal"),
    ),
    "q_matrix": (
        Measure("accuracy", "Same cells", "percent", "cells with the same value in both matrices"),
        Measure("kappa", "Cohen's kappa", "decimal", "agreement beyond chance: 1 is complete, 0 is no better than chance"),
        Measure("hamming", "Different cells", "count", "cells with another value"),
        Measure("fp", "Added", "count", "competencies the matrix requires and the reference does not"),
        Measure("fn", "Left out", "count", "competencies the reference requires and the matrix does not"),
        Measure("unknown", "Not compared", "count", "cells unknown in one of the matrices"),
    ),
    "knowledge_space": (
        Measure("precision", "Precision", "percent", "how many of the structure's states the reference also has"),
        Measure("recall", "Recall", "percent", "how many of the reference's states the structure has"),
        Measure("common", "Shared states", "count", "states in both"),
        Measure("symmetric_difference", "Differences", "count", "states in only one of the two"),
    ),
}

MATCHES = {
    "exactMatch": "the same as",
    "closeMatch": "close to",
    "broadMatch": "part of the broader",
    "narrowMatch": "broader than",
    "relatedMatch": "related to",
}


def in_words(name: str) -> str:
    """buildsTowards -> builds towards"""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name).lower()


def measures_of(kind: str, answers: list[dict]) -> tuple[Measure, ...]:
    """The columns for a kind; for a kind this page does not know, every number the graph gave."""
    if kind in MEASURES:
        return MEASURES[kind]
    keys = [k for k, v in (answers[0]["measures"] if answers else {}).items() if isinstance(v, (int, float))]
    return tuple(Measure(k, in_words(k).replace("_", " ").capitalize(), "decimal", "") for k in keys)


def show(value, form: str) -> str:
    """A measure as text; a dash when the graph gives none (e.g. a division by zero)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "–"
    if form == "percent":
        return f"{value * 100:.1f} %"
    return f"{value:.2f}" if form == "decimal" and isinstance(value, float) else f"{value:g}"


def differences(kind: str, found: dict, items: dict[str, str], competencies: dict[str, str]) -> dict:
    """What differs, ready to list: cells of Q-matrices, or two lists of sentences."""
    if found.get("cells"):
        words = {1: "required", 0: "not required", None: "unknown"}
        return {"cells": [{
            "item": c["item"], "item_text": items.get(c["item"], ""),
            "competency": c["competency"], "competency_text": competencies.get(c["competency"], ""),
            "reference": words.get(c["reference"], c["reference"]),
            "candidate": words.get(c["candidate"], c["candidate"]),
        } for c in found["cells"]]}

    def sentence(entry) -> str:
        if kind == "knowledge_space":
            return "{" + ", ".join(entry) + "}" if entry else "{} (nothing mastered)"
        return f"{entry[0]} before {entry[1]}" if len(entry) == 2 else ", ".join(map(str, entry))

    return {side: [sentence(e) for e in found.get(side) or []] for side in ("only_reference", "only_candidate")}


def plain_math(text: str | None) -> str:
    """Learning Commons writes fractions in LaTeX; show them as plain text: $\\frac{2}{3}$ -> 2/3."""
    def formula(match: re.Match) -> str:
        inner = match.group(1)

        def part(value: str) -> str:
            value = value.strip()
            return value if re.fullmatch(r"\w+|\(.*\)", value) else f"({value})"

        while (after := re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", lambda m: f"{part(m[1])}/{part(m[2])}", inner)) != inner:
            inner = after
        for command, sign in ((r"\times", "×"), (r"\div", "÷"), (r"\cdot", "·"), (r"\leq", "≤"), (r"\geq", "≥")):
            inner = inner.replace(command, sign)
        return inner

    # a formula has no space just inside its dollar signs, so "$5 or $6" stays as it is
    text = re.sub(r"\$(?=\S)([^$]+)(?<=\S)\$(?!\d)", formula, text or "")
    return re.sub(r"(?<!\w)\*(?!\s)([^*]+?)\*(?!\w)", r"\1", text)
