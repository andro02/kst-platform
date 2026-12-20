"""Pages over the knowledge graph, with the graph's API replaced by recorded answers.

The answers have the shapes the graph's API gives (knowledge-graph-storage,
api/README.md); the export is the file in examples/graph-exports, which the
graph produced.
"""

import json
from pathlib import Path

import pytest
from django.core.management import call_command

from conftest import requires_r
from graph import client
from runs import services
from runs.models import ApiToken, Dataset

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
RELATION_EXPORT = (EXAMPLES / "graph-exports" / "pr-pisa-iita-v2.json").read_bytes()
PISA = EXAMPLES / "data" / "pisa.csv"
PISA_HASH = "7102de996a9225d89f7d71e3d81fdf7852995595c9a6cd0ce1bad24ccaff67e5"


def entry(structure_id, kind="prerequisite_relation", test="pisa-2003-daks", label=None, **extra):
    return {"id": structure_id, "kind": kind, "label": label or structure_id, "test": test,
            "activity": "data_driven", "agents": [{"id": "r-daks", "name": "R package DAKS"}],
            "attributed_to": ["r-daks"], "generated_at": "2026-12-06T20:16:31Z", **extra}


STRUCTURES = [
    entry("pr-pisa-iita-v1", label="IITA, v = 1"),
    entry("pr-pisa-iita-v2", label="IITA, v = 2", content_hash="4758c49c8ab943466532820880489a96675929b48391f5fe5f837bd7c5c5bafe"),
    entry("pr-pisa-ita", label="ITA"),
    entry("ks-pisa-iita-v2", kind="knowledge_space", label="Space of IITA v = 2"),
    entry("qm-T1", kind="q_matrix", test="T1", label="Q-matrix for T1"),
]


class FakeGraph:
    """Answers like the graph's API and remembers what it was asked."""

    def __init__(self):
        self.calls = []
        self.imported = []

    def __call__(self, method, path, *, query=None, body=None, raw=False, timeout=10):
        self.calls.append((method, path, query, body))
        if path == "structures":
            return {"structures": [s for s in STRUCTURES
                                   if (not query.get("kind") or s["kind"] == query["kind"])
                                   and (not query.get("test") or s["test"] == query["test"])]}
        if path == "tests":
            return {"tests": [{"id": "pisa-2003-daks", "label": "PISA 2003", "items": 5}]}
        if path.startswith("structures/"):
            parts = path.split("/")
            found = next((s for s in STRUCTURES if s["id"] == parts[1]), None)
            if found is None:
                raise client.GraphError(f"no structure '{parts[1]}'", 404)
            if len(parts) == 2:
                return {**found, "provenance": {"plan": {"id": "daks.iita", "label": "DAKS iita()"},
                                                "parameters": {"version": 2}, "agents": found["agents"],
                                                "inputs": [{"id": "responses-pisa", "label": "PISA responses",
                                                            "sha256": PISA_HASH, "respondents": 340}]}}
            if parts[2] == "content":
                if found["kind"] == "knowledge_space":
                    return {"id": found["id"], "kind": "knowledge_space", "items": ["a", "b"],
                            "states": [[0, 0], [1, 0], [1, 1]]}
                if found["kind"] == "q_matrix":
                    return {"id": found["id"], "kind": "q_matrix", "items": ["i1", "i2"],
                            "competencies": ["c1"], "cells": [[1], [None]]}
                return {"id": found["id"], "kind": found["kind"], "level": "item", "nodes": ["a", "b", "c"],
                        "pairs": [["a", "b"], ["b", "c"], ["a", "c"]], "direct": [["a", "b"], ["b", "c"]]}
            if parts[2] == "lineage":
                return {"structure": found["id"], "nodes": [
                    {"node": f"structure/{found['id']}", "kind": found["kind"], "label": None},
                    {"node": "source/responses-pisa", "kind": "response_dataset", "label": "PISA responses"}],
                    "edges": [{"from": f"structure/{found['id']}", "to": "source/responses-pisa"}]}
            if parts[2] == "export":
                return RELATION_EXPORT
        if path == "compare":
            if query["reference"] == "qm-T1":
                raise client.GraphError("structures over different tests", 400)
            return {"reference": query["reference"], "kind": "prerequisite_relation", "mode": "closure",
                    "results": [{"candidate": c, "measures": {"precision": 1.0, "recall": 0.5, "f1": 0.667, "shd": 4},
                                 "differences": {"only_reference": [["a", "b"]], "only_candidate": []}}
                                for c in query["candidate"]]}
        if path == "response-datasets":
            if query["sha256"] != PISA_HASH:
                return {"response_datasets": []}
            return {"response_datasets": [{"id": "responses-pisa", "label": "PISA responses", "respondents": 340,
                                           "sha256": PISA_HASH, "structures": [
                                               {"id": "pr-pisa-iita-v2", "derivation": "direct"},
                                               {"id": "ks-pisa-iita-v2", "derivation": "indirect"}]}]}
        if path == "imports/platform-step":
            if body["structure"]["id"] == "taken":
                raise client.GraphError("the id 'taken' is already used", 409)
            self.imported.append(body)
            return entry(body["structure"]["id"])
        raise AssertionError(f"unexpected call {method} {path}")


@pytest.fixture
def graph(settings, monkeypatch):
    settings.KG_API_URL = "http://graph.test:8001"
    fake = FakeGraph()
    monkeypatch.setattr(client, "_request", fake)
    return fake


# --- without the graph ---------------------------------------------------------------------


@pytest.mark.django_db
def test_without_the_graph_the_platform_works_and_says_how_to_connect(client, settings):
    settings.KG_API_URL = ""
    assert "Knowledge graph" not in client.get("/data").content.decode()
    page = client.get("/graph/").content.decode()
    assert "KG_API_URL" in page


@pytest.mark.django_db
def test_a_graph_that_does_not_answer_is_reported(client, settings):
    settings.KG_API_URL = "http://127.0.0.1:9"      # nothing listens there
    response = client.get("/graph/")
    assert response.status_code == 503
    assert "does not answer" in response.content.decode()


@pytest.mark.django_db
def test_graph_pages_need_a_sign_in(anonymous_client, graph):
    assert anonymous_client.get("/graph/").status_code == 302


# --- browsing ------------------------------------------------------------------------------


@pytest.mark.django_db
def test_list_structures_usable_ones_first(client, graph):
    page = client.get("/graph/").content.decode()
    assert "Knowledge graph" in page                 # in the menu once connected
    assert page.index("IITA, v = 1") < page.index("Q-matrix for T1")
    filtered = client.get("/graph/?kind=q_matrix").content.decode()
    assert "Q-matrix for T1" in filtered and "IITA, v = 1" not in filtered


@pytest.mark.django_db
def test_a_relation_with_its_provenance_drawing_and_candidates(client, graph):
    page = client.get("/graph/structures/pr-pisa-iita-v2").content.decode()
    assert 'class="hasse' in page                     # drawn
    assert "DAKS iita()" in page and "version = 2" in page and "340 respondents" in page
    assert "pr-pisa-iita-v2 ← PISA responses" in page  # made from; a node without a label shows its id
    assert 'value="pr-pisa-iita-v1"' in page and 'value="pr-pisa-ita"' in page   # same kind and test
    assert 'value="ks-pisa-iita-v2"' not in page
    assert "Use in a pipeline" in page


@pytest.mark.django_db
def test_other_kinds_are_shown_but_not_offered_as_data(client, graph):
    page = client.get("/graph/structures/qm-T1").content.decode()
    assert "q-matrix" in page and "?" in page
    assert "Use in a pipeline" not in page
    space = client.get("/graph/structures/ks-pisa-iita-v2").content.decode()
    assert 'class="hasse' in space and "Use in a pipeline" in space


@pytest.mark.django_db
def test_an_unknown_structure_is_not_found(client, graph):
    assert client.get("/graph/structures/nope").status_code == 404


@pytest.mark.django_db
def test_compare(client, graph):
    page = client.get("/graph/compare?reference=pr-pisa-iita-v1&candidate=pr-pisa-ita&candidate=pr-pisa-iita-v2")
    text = page.content.decode()
    assert "50.0 %" in text and "a before b" in text and text.count("Only in the reference") == 2


@pytest.mark.django_db
def test_compare_explains_a_refusal(client, graph):
    response = client.get("/graph/compare?reference=qm-T1&candidate=pr-pisa-ita", follow=True)
    assert "cannot be compared" in response.content.decode()
    response = client.get("/graph/compare?reference=pr-pisa-iita-v1", follow=True)
    assert "Choose at least one" in response.content.decode()


# --- a structure from the graph as data -----------------------------------------------------


@pytest.mark.django_db
def test_use_a_structure_in_a_pipeline(client, user, graph):
    response = client.post("/graph/structures/pr-pisa-iita-v2/use")
    dataset = Dataset.objects.get(owner=user)
    assert response.url == f"/pipelines/new?data={dataset.pk}"
    assert dataset.kind == "prerequisite_relation" and dataset.source == "graph:pr-pisa-iita-v2"
    assert bytes(dataset.content) == RELATION_EXPORT
    assert dataset.content_hash == STRUCTURES[1]["content_hash"]   # the graph's hash, unchanged

    builder = client.get(response.url).content.decode()
    config = json.loads(builder.split('id="builder-config" type="application/json">')[1].split("</script>")[0])
    assert config["preselect"] == str(dataset.pk)

    again = client.post("/graph/structures/pr-pisa-iita-v2/use")      # no second copy
    assert again.url == response.url and Dataset.objects.count() == 1
    assert "Already in your data" in client.get("/graph/structures/pr-pisa-iita-v2").content.decode()
    assert 'href="/graph/structures/pr-pisa-iita-v2"' in client.get("/data").content.decode()


@pytest.mark.django_db
def test_what_the_graph_knows_about_uploaded_responses(client, user, graph):
    pisa = services.store_dataset(owner=user, name="PISA", raw=PISA.read_bytes(), filename="pisa.csv")
    assert pisa.content_hash == PISA_HASH
    assert f"/graph/responses/{pisa.pk}" in client.get("/data").content.decode()
    page = client.get(f"/graph/responses/{pisa.pk}").content.decode()
    assert "PISA responses" in page and "IITA, v = 2" in page and "from a structure made from them" in page

    chain = EXAMPLES / "data" / "chain_example.csv"
    other = services.store_dataset(owner=user, name="chain", raw=chain.read_bytes(), filename="chain.csv")
    assert "does not have these responses" in client.get(f"/graph/responses/{other.pk}").content.decode()


@pytest.mark.django_db
def test_someone_elses_responses_are_not_checked(client, other_user, graph):
    theirs = services.store_dataset(owner=other_user, name="PISA", raw=PISA.read_bytes(), filename="pisa.csv")
    assert client.get(f"/graph/responses/{theirs.pk}").status_code == 404


# --- sending a step to the graph -----------------------------------------------------------

DERIVE_AND_SPAN = {"steps": [
    {"id": "derive", "analysis": "daks.iita", "inputs": {"responses": "data.responses"}},
    {"id": "space", "analysis": "kst.space", "inputs": {"relation": "derive"}},
    {"id": "fit", "analysis": "kst.validate", "inputs": {"structure": "space", "responses": "data.responses"}},
]}


@pytest.fixture
def pisa_run(user):
    pisa = services.store_dataset(owner=user, name="PISA", raw=PISA.read_bytes(), filename="pisa.csv")
    return services.run(user, DERIVE_AND_SPAN, {"responses": str(pisa.pk)})


@requires_r
@pytest.mark.django_db
def test_the_run_page_offers_to_send_only_what_the_graph_takes(client, graph, pisa_run):
    page = client.get(f"/runs/{pisa_run.pk}").content.decode()
    assert page.count("Send to the graph</button>") == 2       # derive and space, not fit
    assert f'value="pr-daks-iita-{str(pisa_run.pk)[:8]}"' in page
    assert "Send the relation it was built from first" in page


@requires_r
@pytest.mark.django_db
def test_send_a_step(client, graph, pisa_run):
    response = client.post(f"/graph/runs/{pisa_run.pk}/steps/derive/send",
                           {"structure_id": "pr-mine", "label": "My IITA", "test_id": "", "test_label": ""})
    assert response.url == "/graph/structures/pr-mine"
    assert graph.imported == [{"run": str(pisa_run.pk), "step": "derive",
                               "structure": {"id": "pr-mine", "label": "My IITA"}}]

    page = client.get(f"/runs/{pisa_run.pk}").content.decode()
    assert 'In the knowledge graph as <a href="/graph/structures/pr-mine">' in page
    assert page.count("Send to the graph</button>") == 1          # only the space is left
    assert 'name="relation" value="pr-mine"' in page             # built from the step just sent

    client.post(f"/graph/runs/{pisa_run.pk}/steps/space/send", {"structure_id": "ks-mine", "relation": "pr-mine"})
    assert graph.imported[-1]["relation"] == "pr-mine"
    assert "Send to the graph</button>" not in client.get(f"/runs/{pisa_run.pk}").content.decode()


@requires_r
@pytest.mark.django_db
def test_sending_with_a_new_test_and_a_refusal(client, graph, pisa_run):
    client.post(f"/graph/runs/{pisa_run.pk}/steps/derive/send",
                {"structure_id": "pr-new", "test_id": "spring-2026", "test_label": "Spring test"})
    assert graph.imported[-1]["test"] == {"id": "spring-2026", "label": "Spring test"}

    refused = client.post(f"/graph/runs/{pisa_run.pk}/steps/derive/send", {"structure_id": "taken"}, follow=True)
    assert "already used" in refused.content.decode()
    not_taken = client.post(f"/graph/runs/{pisa_run.pk}/steps/fit/send", {"structure_id": "x"}, follow=True)
    assert "does not take kst.validate" in not_taken.content.decode()


@requires_r
@pytest.mark.django_db
def test_someone_elses_run_cannot_be_sent(client, other_user, graph):
    pisa = services.store_dataset(owner=other_user, name="PISA", raw=PISA.read_bytes(), filename="pisa.csv")
    theirs = services.run(other_user, DERIVE_AND_SPAN, {"responses": str(pisa.pk)})
    assert client.post(f"/graph/runs/{theirs.pk}/steps/derive/send", {"structure_id": "x"}).status_code == 404
    assert graph.imported == []


# --- the graph reading runs back ------------------------------------------------------------


@requires_r
@pytest.mark.django_db
def test_the_graphs_service_key_reads_any_run_but_changes_nothing(anonymous_client, pisa_run, capsys):
    call_command("service_key")
    key = capsys.readouterr().out.strip()
    assert ApiToken.objects.get(key=key).user.username == "knowledge-graph"
    auth = {"Authorization": f"Token {key}"}

    run = anonymous_client.get(f"/api/runs/{pisa_run.pk}", headers=auth)
    assert run.status_code == 200
    assert anonymous_client.get(f"/api/runs/{pisa_run.pk}/steps/derive", headers=auth).status_code == 200
    dataset_id = run.json()["data"]["responses"]
    assert anonymous_client.get(f"/api/datasets/{dataset_id}/content", headers=auth).status_code == 200
    assert anonymous_client.get("/api/runs", headers=auth).json()["runs"] == []      # lists stay its own

    call_command("service_key")                                   # a new key replaces the old one
    assert anonymous_client.get(f"/api/runs/{pisa_run.pk}", headers=auth).status_code == 401
    assert ApiToken.objects.count() == 1
