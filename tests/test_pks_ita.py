"""pks.ita: item tree analysis, a second method for deriving a relation."""

from pathlib import Path

import pytest

from conftest import requires_r
from ksplatform import AnalysisError, ParameterError, ResponseDataset, run_analysis
from ksplatform.pipelines import next_options, run_pipeline

pytestmark = requires_r

PISA = Path(__file__).resolve().parents[1] / "examples" / "data" / "pisa.csv"


@pytest.fixture(scope="module")
def chain_fit(chain_dataset):
    return run_analysis("pks.ita", {"responses": chain_dataset})


def test_finds_the_simulated_chain_in_platform_direction(chain_fit):
    assert {tuple(p) for p in chain_fit.result["pairs"]} == {("a", "b"), ("a", "c"), ("b", "c")}
    assert chain_fit.result["items"] == ["a", "b", "c", "d"]
    assert chain_fit.result["relation_form"] == "transitive_closure"


def test_reports_the_chosen_threshold_and_counterexamples(chain_fit, chain_dataset):
    result = chain_fit.result
    assert result["threshold_search"] == "local"
    assert result["threshold"] in result["candidate_thresholds"]
    # counterexamples to (a, b): respondents who solved b without solving a
    rows = chain_dataset.responses
    expected = [sum(1 for r in rows if r[chain_dataset.items.index(b)] and not r[chain_dataset.items.index(a)])
                for a, b in result["pairs"]]
    assert result["counterexamples"] == expected
    assert all(count <= result["threshold"] for count in expected)


def test_a_larger_threshold_accepts_more_links(chain_dataset, chain_fit):
    loose = run_analysis("pks.ita", {"responses": chain_dataset}, {"threshold": 24}).result
    assert loose["threshold_search"] is None and loose["threshold"] == 24
    assert {tuple(p) for p in chain_fit.result["pairs"]} < {tuple(p) for p in loose["pairs"]}


def test_a_threshold_that_breaks_transitivity_is_an_error(chain_dataset):
    with pytest.raises(AnalysisError, match="not transitive"):
        run_analysis("pks.ita", {"responses": chain_dataset}, {"threshold": 51})


def test_invalid_parameters_never_reach_r(chain_dataset):
    with pytest.raises(ParameterError, match="at least 0"):
        run_analysis("pks.ita", {"responses": chain_dataset}, {"threshold": -1})
    with pytest.raises(ParameterError, match="one of"):
        run_analysis("pks.ita", {"responses": chain_dataset}, {"search": "everywhere"})


def test_ita_and_iita_differ_on_real_data():
    # PISA 2003 (DAKS::pisa): two methods over the same responses (task T9 of the graph project)
    pisa = ResponseDataset.from_csv_file(PISA)
    iita = {tuple(p) for p in run_analysis("daks.iita", {"responses": pisa}).result["pairs"]}
    ita = {tuple(p) for p in run_analysis("pks.ita", {"responses": pisa}).result["pairs"]}
    assert pisa.n_respondents == 340
    assert ita != iita and ita < iita


def test_offered_as_a_derivation_step_and_chains_into_a_space(chain_dataset):
    assert "pks.ita" in {o["analysis"] for o in next_options([], {"responses": "responses"})}
    spec = {"steps": [
        {"id": "derive", "analysis": "pks.ita", "inputs": {"responses": "data.responses"}},
        {"id": "space", "analysis": "kst.space", "inputs": {"relation": "derive"}},
    ]}
    run = run_pipeline(spec, {"responses": chain_dataset})
    assert len(run.steps["space"].result["states"]) == 8
