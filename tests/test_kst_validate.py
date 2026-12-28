import pytest

from conftest import EXAMPLES, requires_r
from ksplatform import AnalysisError, ResponseDataset, run_analysis

pytestmark = requires_r


@pytest.fixture(scope="module")
def true_fit(true_structure, chain_dataset):
    return run_analysis("kst.validate", {"structure": true_structure, "responses": chain_dataset}).result


@pytest.fixture(scope="module")
def reversed_fit(reversed_structure, chain_dataset):
    return run_analysis("kst.validate", {"structure": reversed_structure, "responses": chain_dataset}).result


def test_true_structure_fits_well(true_fit):
    assert true_fit["gamma"] > 0.8
    assert true_fit["vc"] < 0.05
    assert true_fit["di"] < 0.1
    assert true_fit["n_respondents"] == 200


def test_true_structure_fits_better_than_reversed(true_fit, reversed_fit):
    assert true_fit["gamma"] > reversed_fit["gamma"]
    assert true_fit["vc"] < reversed_fit["vc"]
    assert true_fit["di"] < reversed_fit["di"]
    assert true_fit["da"] < reversed_fit["da"]


def test_di_distribution_counts_every_respondent(true_fit):
    assert sum(true_fit["di_distribution"].values()) == 200


def test_response_column_order_does_not_matter(true_structure, true_fit):
    shuffled = ResponseDataset.from_csv_bytes(
        b"d,c,b,a\n" + b"\n".join(b"0,0,0,1" for _ in range(5)) + b"\n"
    )
    original = ResponseDataset.from_csv_bytes(b"a,b,c,d\n" + b"\n".join(b"1,0,0,0" for _ in range(5)) + b"\n")
    assert (
        run_analysis("kst.validate", {"structure": true_structure, "responses": shuffled}).result["di"]
        == run_analysis("kst.validate", {"structure": true_structure, "responses": original}).result["di"]
    )


def test_items_must_match(true_structure):
    other = ResponseDataset.from_csv_bytes(b"a,b,c,x\n1,0,0,0\n")
    with pytest.raises(AnalysisError, match="same items"):
        run_analysis("kst.validate", {"structure": true_structure, "responses": other})


@pytest.mark.django_db
def test_many_items_are_checked_without_the_measure_that_is_too_slow(client, user):
    from runs import services

    raw = (EXAMPLES / "fraction_subtraction.csv").read_bytes()
    data = services.store_dataset(owner=user, name="fractions", raw=raw, filename="f.csv")
    run = services.run(user, {"steps": [
        {"id": "ita", "analysis": "pks.ita", "inputs": {"responses": "data.responses"}},
        {"id": "space", "analysis": "kst.space", "inputs": {"relation": "ita"}},
        {"id": "fit", "analysis": "kst.validate", "inputs": {"structure": "space", "responses": "data.responses"}},
    ]}, {"responses": str(data.pk)})
    result = run.step_runs.get(step_id="fit").result
    assert run.status == "succeeded" and result["da"] is None and result["di"] > 0
    assert "Not computed" in client.get(f"/runs/{run.pk}").content.decode()
