"""HTTP API and database: the web layer around the core."""

import json
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from conftest import requires_r
from ksplatform import AnalysisRun, ResponseDataset
from runs.models import Dataset, PipelineRun, StepRun

pytestmark = pytest.mark.django_db

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
CHAIN = EXAMPLES / "data" / "chain_example.csv"
PISA = EXAMPLES / "data" / "pisa.csv"
GRAPH_RELATION = EXAMPLES / "graph-exports" / "pr-pisa-iita-v2.json"
GRAPH_RELATION_HASH = "4758c49c8ab943466532820880489a96675929b48391f5fe5f837bd7c5c5bafe"


def upload(client, path: Path, name: str | None = None, **extra):
    data = {"file": SimpleUploadedFile(path.name, path.read_bytes()), **extra}
    if name:
        data["name"] = name
    return client.post("/api/datasets", data)


def post_json(client, url, body):
    return client.post(url, json.dumps(body), content_type="application/json")


def chain_pipeline():
    return json.loads((EXAMPLES / "pipelines" / "derive-check-assess.json").read_text())


# --- catalogue -----------------------------------------------------------------------

def test_catalogue_and_analysis_description(client):
    categories = client.get("/api/catalogue").json()["categories"]
    assert "derive_structure" in [c["category"] for c in categories]
    iita = client.get("/api/analyses/daks.iita").json()
    assert iita["parameters"][0]["name"] == "version"
    assert client.get("/api/analyses/nope.nothing").status_code == 404


def test_wrong_method_is_refused(client):
    assert client.post("/api/catalogue").status_code == 405


# --- datasets ------------------------------------------------------------------------

def test_upload_responses_keeps_the_file_byte_for_byte(client):
    response = upload(client, CHAIN, name="chain")
    assert response.status_code == 201
    body = response.json()
    assert body["kind"] == "responses" and body["size"] == 200 and body["items"] == ["a", "b", "c", "d"]
    assert body["content_hash"] == ResponseDataset.from_csv_file(CHAIN).content_hash
    assert client.get(f"/api/datasets/{body['id']}/content").content == CHAIN.read_bytes()


def test_upload_a_structure_exported_from_the_graph(client):
    body = upload(client, GRAPH_RELATION, source="knowledge graph").json()
    assert body["kind"] == "prerequisite_relation"
    assert body["content_hash"] == GRAPH_RELATION_HASH
    assert body["source"] == "knowledge graph"


@pytest.mark.parametrize(
    "filename, content, message",
    [
        ("bad.csv", b"a,b\n1,2\n", "0 or 1"),
        ("bad.json", b"{not json", "Expecting"),
        ("bad.json", b'{"items": ["a"]}', "either 'pairs' or 'states'"),
        ("bad.json", b'{"items": ["a", "b"], "pairs": [["a", "x"]]}', "unknown item"),
    ],
)
def test_invalid_uploads_are_refused_with_a_reason(client, filename, content, message):
    response = client.post("/api/datasets", {"file": SimpleUploadedFile(filename, content)})
    assert response.status_code == 400 and message in response.json()["error"]
    assert Dataset.objects.count() == 0


def test_upload_needs_a_file(client):
    assert client.post("/api/datasets", {}).status_code == 400


def test_datasets_are_listed(client):
    upload(client, CHAIN)
    upload(client, GRAPH_RELATION)
    kinds = {d["kind"] for d in client.get("/api/datasets").json()["datasets"]}
    assert kinds == {"responses", "prerequisite_relation"}
    assert client.get("/api/datasets/not-a-uuid").status_code == 404


# --- building a pipeline ---------------------------------------------------------------

def test_options_offer_only_steps_that_can_run(client):
    dataset = upload(client, CHAIN).json()["id"]
    first = post_json(client, "/api/pipelines/options", {"steps": [], "data": {"responses": dataset}}).json()
    assert {o["category"] for o in first["options"]} == {"derive_structure"}

    steps = chain_pipeline()["steps"][:1]
    after = post_json(client, "/api/pipelines/options", {"steps": steps, "data": {"responses": dataset}}).json()
    assert "kst.space" in {o["analysis"] for o in after["options"]}


def test_unknown_dataset_is_a_problem(client):
    response = post_json(client, "/api/pipelines/options", {"steps": [], "data": {"responses": "nope"}})
    assert response.status_code == 400 and "no dataset" in response.json()["problems"][0]


def test_check_lists_problems_without_running(client):
    dataset = upload(client, CHAIN).json()["id"]
    spec = {"steps": [{"id": "space", "analysis": "kst.space", "inputs": {"relation": "data.responses"}}]}
    body = post_json(client, "/api/pipelines/check", {"spec": spec, "data": {"responses": dataset}}).json()
    assert body["ok"] is False and "needs prerequisite_relation" in body["problems"][0]
    ok = post_json(client, "/api/pipelines/check", {"spec": chain_pipeline(), "data": {"responses": dataset}})
    assert ok.json() == {"ok": True, "problems": [], "warnings": []}


def test_an_invalid_pipeline_runs_nothing_and_stores_nothing(client):
    dataset = upload(client, CHAIN).json()["id"]
    spec = {"steps": [{"id": "x", "analysis": "nope.nothing", "inputs": {}}]}
    response = post_json(client, "/api/runs", {"spec": spec, "data": {"responses": dataset}})
    assert response.status_code == 400 and response.json()["problems"]
    assert PipelineRun.objects.count() == 0


def test_a_body_that_is_not_json_is_refused(client):
    response = client.post("/api/runs", b"{oops", content_type="application/json")
    assert response.status_code == 400


# --- running ----------------------------------------------------------------------------

@requires_r
def test_run_is_stored_with_every_step_and_its_provenance(client):
    dataset = upload(client, CHAIN).json()
    response = post_json(client, "/api/runs", {"spec": chain_pipeline(), "data": {"responses": dataset["id"]}})
    assert response.status_code == 201
    run = response.json()
    assert run["status"] == "succeeded" and run["steps"] == [s["analysis"] for s in chain_pipeline()["steps"]]
    assert run["results"]["derive"]["input_hashes"] == {"responses": dataset["content_hash"]}
    assert run["results"]["fit"]["result"]["gamma"] > 0.8

    # stored: it can be read back, and listed
    assert StepRun.objects.filter(pipeline_id=run["id"]).count() == 5
    assert client.get(f"/api/runs/{run['id']}").json() == run
    assert [r["id"] for r in client.get("/api/runs").json()["runs"]] == [run["id"]]


@requires_r
def test_a_step_is_served_exactly_as_the_core_gives_it(client):
    # the knowledge graph reads runs in the form of AnalysisRun.to_dict()
    dataset = upload(client, CHAIN).json()["id"]
    run = post_json(client, "/api/runs", {"spec": chain_pipeline(), "data": {"responses": dataset}}).json()
    step = client.get(f"/api/runs/{run['id']}/steps/derive").json()
    assert set(step) == set(AnalysisRun.__dataclass_fields__)
    assert step["analysis_id"] == "daks.iita" and step["params"] == {"version": 2}
    assert client.get(f"/api/runs/{run['id']}/steps/nope").status_code == 404


@requires_r
def test_a_pipeline_from_a_graph_export(client):
    relation = upload(client, GRAPH_RELATION, source="knowledge graph").json()["id"]
    responses = upload(client, PISA).json()["id"]
    spec = json.loads((EXAMPLES / "pipelines" / "from-graph.json").read_text())
    run = post_json(client, "/api/runs", {"spec": spec, "data": {"relation": relation, "responses": responses}}).json()
    assert run["status"] == "succeeded"
    assert run["results"]["space"]["input_hashes"] == {"relation": GRAPH_RELATION_HASH}


@requires_r
def test_a_failing_step_is_stored_as_a_failed_run(client):
    relation = upload(client, GRAPH_RELATION).json()["id"]     # items a..e
    responses = upload(client, CHAIN).json()["id"]             # items a..d: kst.validate will fail
    spec = json.loads((EXAMPLES / "pipelines" / "from-graph.json").read_text())
    run = post_json(client, "/api/runs", {"spec": spec, "data": {"relation": relation, "responses": responses}}).json()
    assert run["status"] == "failed" and run["failed_step"] == "fit"
    assert "same items" in run["error"]
    assert list(run["results"]) == ["space"]
