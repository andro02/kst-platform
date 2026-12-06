"""Descriptions of the kinds of data analyses take and return.

Analyses name their inputs and output by kind. The interface and the MCP
description show these texts, so a user knows what a step needs and gives.
A new kind is a new entry here.
"""

KINDS: dict[str, str] = {
    "responses": (
        "Binary response data: respondents x items, 1 = solved, 0 = not solved, "
        "with the item ids as column names."
    ),
    "prerequisite_relation": (
        "Prerequisite relation between items: pairs (a, b) meaning a is a prerequisite "
        "of b (whoever masters b also masters a), with the list of all items."
    ),
    "knowledge_structure": (
        "Knowledge structure: the admissible knowledge states, each a 0/1 row over the "
        "items; contains the empty and the full state."
    ),
    "fit_measures": (
        "How well a structure fits response data: gamma index, violational coefficient, "
        "discrepancy index and distance agreement."
    ),
    "blim_fit": (
        "A fitted basic local independence model: careless error and lucky guess "
        "probability per item, state probabilities, likelihood, AIC and BIC."
    ),
    "assessment": (
        "Assessment of every respondent: knowledge state, what they can learn next "
        "(outer fringe) and what they learned last (inner fringe)."
    ),
}
