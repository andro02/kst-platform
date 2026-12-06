"""kst.assess and pks.assess: same question, two methods, same output form."""

import subprocess

import pytest

from conftest import requires_r
from ksplatform import KnowledgeStructure, ParameterError, ResponseDataset, run_analysis

pytestmark = requires_r


def r_package_version(package: str) -> tuple[int, ...]:
    out = subprocess.run(
        ["Rscript", "-e", f'cat(as.character(packageVersion("{package}")))'], capture_output=True, text=True
    ).stdout
    return tuple(int(part) for part in out.replace("-", ".").split("."))


requires_pks_predict = pytest.mark.skipif(r_package_version("pks") < (0, 7), reason="pks.assess needs pks >= 0.7-0")

ANALYSES = ["kst.assess", pytest.param("pks.assess", marks=requires_pks_predict)]


@pytest.fixture(scope="module", params=ANALYSES)
def assessment(request, true_structure, chain_dataset):
    return request.param, run_analysis(request.param, {"structure": true_structure, "responses": chain_dataset})


def fringes(structure: KnowledgeStructure, state: list[int]) -> tuple[set[str], set[str]]:
    """Outer and inner fringe by definition, to check the packages against."""
    states = {tuple(row) for row in structure.states}
    outer, inner = set(), set()
    for i, item in enumerate(structure.items):
        changed = list(state)
        changed[i] = 1 - changed[i]
        if tuple(changed) in states:
            (inner if state[i] else outer).add(item)
    return outer, inner


def test_every_respondent_gets_a_state_of_the_structure(assessment, true_structure):
    _, run = assessment
    respondents = run.result["respondents"]
    assert run.result["n_respondents"] == len(respondents) == 200
    states = {tuple(row) for row in true_structure.states}
    assert all(tuple(r["state"]) in states for r in respondents)


def test_fringes_match_their_definition(assessment, true_structure):
    _, run = assessment
    for respondent in run.result["respondents"]:
        outer, inner = fringes(true_structure, respondent["state"])
        assert set(respondent["outer_fringe"]) == outer
        assert set(respondent["inner_fringe"]) == inner


def test_empty_state_has_an_outer_fringe(assessment):
    _, run = assessment
    empty = next(r for r in run.result["respondents"] if not any(r["state"]))
    assert set(empty["outer_fringe"]) == {"a", "d"}
    assert empty["inner_fringe"] == []


def test_patterns_that_are_states_are_kept(assessment, true_structure, chain_dataset):
    analysis, run = assessment
    states = {tuple(row) for row in true_structure.states}
    pairs = [(tuple(p), tuple(r["state"])) for p, r in zip(chain_dataset.responses, run.result["respondents"])]
    kept = [pattern == state for pattern, state in pairs if pattern in states]
    if analysis == "kst.assess":
        assert all(kept)  # deterministic: a pattern that is a state is that state
    else:
        assert sum(kept) / len(kept) > 0.95  # probabilistic: almost always


@requires_pks_predict
def test_probabilities_and_methods_differ_only_on_noisy_patterns(true_structure, chain_dataset):
    inputs = {"structure": true_structure, "responses": chain_dataset}
    kst = run_analysis("kst.assess", inputs).result["respondents"]
    pks = run_analysis("pks.assess", inputs).result["respondents"]
    assert all(0 < r["probability"] <= 1 for r in pks)

    states = {tuple(row) for row in true_structure.states}
    for pattern, a, b in zip(chain_dataset.responses, kst, pks):
        if a["state"] != b["state"]:
            assert tuple(pattern) not in states


@requires_pks_predict
def test_pks_response_column_order_does_not_matter(true_structure, chain_dataset):
    items = chain_dataset.items[::-1]
    rows = [[row[chain_dataset.items.index(item)] for item in items] for row in chain_dataset.responses]
    data = ",".join(items) + "\n" + "\n".join(",".join(map(str, row)) for row in rows) + "\n"
    shuffled = ResponseDataset.from_csv_bytes(data.encode())

    original = run_analysis("pks.assess", {"structure": true_structure, "responses": chain_dataset})
    reordered = run_analysis("pks.assess", {"structure": true_structure, "responses": shuffled})
    assert [r["state"] for r in reordered.result["respondents"]] == [
        r["state"] for r in original.result["respondents"]
    ]


@requires_pks_predict
def test_pks_invalid_method(true_structure, chain_dataset):
    with pytest.raises(ParameterError, match="method"):
        run_analysis("pks.assess", {"structure": true_structure, "responses": chain_dataset}, {"method": "XYZ"})
