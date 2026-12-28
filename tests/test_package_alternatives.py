"""Different packages for the same step must agree where they implement the same method."""

import importlib.util

import pytest

from conftest import requires_learning_spaces, requires_r
from ksplatform import AnalysisError, PrerequisiteRelation, ResponseDataset, list_analyses, run_analysis
from ksplatform.pipelines import next_options

SPACE_BUILDERS = [
    "kst.space",
    "daks.space",
    pytest.param("learning_spaces.space", marks=requires_learning_spaces),
]

RELATIONS = {
    "chain with isolated item": PrerequisiteRelation(list("abcd"), [("a", "b"), ("b", "c")]),
    "closure given": PrerequisiteRelation(list("abc"), [("a", "b"), ("b", "c"), ("a", "c")], "transitive_closure"),
    "cycle (equivalent items)": PrerequisiteRelation(list("abc"), [("a", "b"), ("b", "a")]),
    "no links": PrerequisiteRelation(list("abc")),
}

EXPECTED_SIZES = {"chain with isolated item": 8, "closure given": 4, "cycle (equivalent items)": 4, "no links": 8}


def test_each_step_offers_several_packages():
    packages = lambda category: {a.package for a in list_analyses(category)}  # noqa: E731
    assert packages("derive_structure") == {"DAKS", "learning_spaces", "pks"}
    assert packages("build_structure") == {"kst", "DAKS", "learning_spaces"}


def test_pipelines_offer_every_package_for_a_step():
    assert {o["analysis"] for o in next_options([], {"responses": "responses"})} == {
        "daks.iita",
        "learning_spaces.iita",
        "pks.ita",
    }


@requires_r
@pytest.mark.parametrize("builder", SPACE_BUILDERS)
@pytest.mark.parametrize("name", RELATIONS)
def test_space_builders_give_identical_states(builder, name):
    expected = run_analysis("kst.space", {"relation": RELATIONS[name]}).result
    result = run_analysis(builder, {"relation": RELATIONS[name]}).result
    assert len(result["states"]) == EXPECTED_SIZES[name]
    assert result == expected  # same states, same order


@requires_r
@requires_learning_spaces
@pytest.mark.parametrize("version", [1, 2, 3])
def test_iita_in_r_and_python_agree(chain_dataset, version):
    daks = run_analysis("daks.iita", {"responses": chain_dataset}, {"version": version}).result
    python = run_analysis("learning_spaces.iita", {"responses": chain_dataset}, {"version": version}).result
    assert sorted(map(tuple, python["pairs"])) == sorted(map(tuple, daks["pairs"]))
    assert python["error_rate"] == pytest.approx(daks["error_rate"])
    assert python["diff"] == pytest.approx(daks["diff"])
    assert python["selection_set_index"] == daks["selection_set_index"]
    assert python["items"] == daks["items"] and python["relation_form"] == daks["relation_form"]


@requires_learning_spaces
def test_python_run_records_package_versions(chain_dataset):
    run = run_analysis("learning_spaces.iita", {"responses": chain_dataset})
    assert run.environment["packages"]["learning_spaces"] == "0.2.0"
    assert run.environment["python_version"]
    assert run.input_hashes == {"responses": chain_dataset.content_hash}


@requires_learning_spaces
def test_bad_input_is_an_error_not_an_exit():
    one_item = ResponseDataset.from_csv_bytes(b"a\n1\n0\n")
    with pytest.raises(AnalysisError, match="at least two items"):
        run_analysis("learning_spaces.iita", {"responses": one_item})


@requires_learning_spaces
def test_learning_spaces_sys_exit_is_an_error_with_the_reason():
    constant = ResponseDataset.from_csv_bytes(b"a,b\n1,0\n1,0\n")
    with pytest.raises(AnalysisError, match="nobody solved b"):
        run_analysis("learning_spaces.iita", {"responses": constant})


def test_closure_in_python():
    relation = PrerequisiteRelation(list("abcd"), [("a", "b"), ("b", "c"), ("c", "a")])
    assert relation.transitive_closure() == {(x, y) for x in "abc" for y in "abc" if x != y}
    assert PrerequisiteRelation(list("ab")).transitive_closure() == set()


@pytest.mark.skipif(importlib.util.find_spec("learning_spaces") is None, reason="learning_spaces is not installed here")
def test_learning_spaces_state2imp_is_still_a_stub():
    # learning_spaces 0.2.0 ships state2imp as `return {}`: it silently gives no relation,
    # so the platform does not offer it. If this test fails, the package implemented it
    # and a learning_spaces.relation analysis can be added.
    import numpy as np
    from learning_spaces.kst import state2imp

    chain = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [1, 1, 1]])
    assert state2imp(chain) == {}
