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
    entry("ks-pisa-other", kind="knowledge_space", label="Another space"),
    entry("qm-T1", kind="q_matrix", test="T1", scheme="K", label="Q-matrix for T1"),
    entry("qm-T1-llm", kind="q_matrix", test="T1", scheme="K", label="Q-matrix from a model"),
    entry("pr-K", test=None, scheme="K", label="Order of competencies"),
    entry("cm-K", kind="competency_mapping", test=None, from_scheme="K", to_scheme="LC", label="K to standards"),
]
TESTS = {"pisa-2003-daks": [{"id": "a", "text": None}],
         "T1": [{"id": "i1", "text": "2/5 + 12/8 = ?"}, {"id": "i2", "text": None}]}
SCHEMES = {"K": [{"id": "c1", "label": "Common denominator"}, {"id": "c2", "label": "Reducing"}],
           "LC": [{"id": "uuid-1", "label": "5.NF.A.1"}]}
COUNTERPARTS = {"scheme": "K", "label": None, "competencies": [
    {"id": "c1", "label": "Common denominator", "definition": None, "url": None, "counterparts": [{
        "mapping": "cm-K", "scheme": "LC", "match": "broadMatch", "status": "proposed", "rationale": "Same skill.",
        "counterpart": {"id": "uuid-1", "label": "5.NF.A.1", "url": "https://standards.test/1",
                        "definition": "Add fractions, e.g. $\\frac{2}{3} + \\frac{5}{4}$."},
        "links": [
            {"relation": "buildsOn", "mapped_from": ["c2"], "structure": "lp",
             "competency": {"id": "uuid-2", "label": "4.NF.A.1", "definition": "Equivalent fractions.",
                            "url": "javascript:alert(1)"}},
            {"relation": "buildsTowards", "mapped_from": [], "structure": "lp",
             "competency": {"id": "uuid-3", "label": "6.NS.A.1", "definition": "Divide.", "url": None}}]}]},
    {"id": "c2", "label": "Reducing", "definition": None, "url": None, "counterparts": []}]}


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
        if path.startswith("tests/"):
            return {"id": path[6:], "label": None, "items": TESTS[path[6:]]}
        if path == "schemes/K/counterparts":
            return json.loads(json.dumps(COUNTERPARTS))
        if path.startswith("schemes/"):
            if path.split("/")[1] not in SCHEMES:
                raise client.GraphError("no such scheme", 404)
            return {"id": path[8:], "label": None, "competencies": SCHEMES[path[8:]]}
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
                            "competencies": ["c1"], "cells": [[1], [1 if found["id"] == "qm-T1-llm" else None]]}
                if found["kind"] == "competency_mapping":
                    return {"id": found["id"], "kind": found["kind"], "links": [
                        {"competency": "c1", "match": "broadMatch", "counterpart": "uuid-1", "status": "proposed"}]}
                if not found["test"]:
                    return {"id": found["id"], "kind": found["kind"], "level": "competency", "nodes": ["c1", "c2"],
                            "pairs": [["c1", "c2"]], "direct": [["c1", "c2"]]}
                return {"id": found["id"], "kind": found["kind"], "level": "item", "nodes": ["a", "b", "c"],
                        "pairs": [["a", "b"], ["b", "c"], ["a", "c"]], "direct": [["a", "b"], ["b", "c"]]}
            if parts[2] == "lineage":
                return {"structure": found["id"], "nodes": [
                    {"node": f"structure/{found['id']}", "kind": found["kind"], "label": None},
                    {"node": "source/responses-pisa", "kind": "response_dataset", "label": "PISA responses"}],
                    "edges": [{"from": f"structure/{found['id']}", "to": "source/responses-pisa"}]}
            if parts[2] == "provenance":
                return b"@prefix prov: <http://www.w3.org/ns/prov#> ."
            if parts[2] == "export":
                if not found["test"]:
                    raise client.GraphError("no relation with covered items in the store", 400)
                if found["id"] == "qm-T1-llm":
                    return b"item,c1\ni1,1\ni2,1\n"
                if found["kind"] == "q_matrix":
                    if not query.get("unknown"):
                        raise client.GraphError("unknown cells i2 / c1", 400)
                    return b"item,c1\ni1,1\ni2,NA\n"
                return RELATION_EXPORT
        if path == "compare":
            if query["reference"] == "qm-T1" and "pr-pisa-ita" in query["candidate"]:
                raise client.GraphError("structures over different tests", 400)
            if query["reference"] == "qm-T1":
                return {"reference": "qm-T1", "kind": "q_matrix", "mode": None, "results": [{
                    "candidate": "qm-T1-llm",
                    "measures": {"cells": 4, "unknown": 1, "tp": 1, "tn": 1, "fp": 1, "fn": 0, "accuracy": 0.75,
                                 "hamming": 1, "tpr": 1.0, "tnr": 0.5, "kappa": None},
                    "differences": {"cells": [{"item": "i1", "competency": "c1", "reference": 0, "candidate": 1}]}}]}
            if query["reference"] == "ks-pisa-iita-v2":
                return {"reference": query["reference"], "kind": "knowledge_space", "mode": None, "results": [{
                    "candidate": "ks-pisa-other",
                    "measures": {"common": 6, "only_reference": 2, "only_candidate": 0, "precision": 1.0,
                                 "recall": 0.75, "symmetric_difference": 2, "distance_candidate_to_reference": 0.0,
                                 "distance_reference_to_candidate": 0.5},
                    "differences": {"only_reference": [["a", "b", "c"], ["a", "b"]], "only_candidate": [[]]}}]}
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
    assert "2/5 + 12/8 = ?" in page and "Common denominator" in page           # texts, not only ids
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


@pytest.mark.django_db
def test_compare_q_matrices_with_their_own_measures(client, graph):
    page = client.get("/graph/compare?reference=qm-T1&candidate=qm-T1-llm").content.decode()
    assert "75.0 %" in page and "Same cells" in page and "Cohen&#x27;s kappa" in page
    assert "Precision" not in page
    assert '<td class="num">–</td>' in page                                    # kappa the graph could not compute
    assert "2/5 + 12/8 = ?" in page and "c1: Common denominator" in page       # what differs, in words
    assert '<td class="nowrap">not required</td><td class="nowrap">required</td>' in page


@pytest.mark.django_db
def test_compare_knowledge_spaces_by_their_states(client, graph):
    page = client.get("/graph/compare?reference=ks-pisa-iita-v2&candidate=ks-pisa-other").content.decode()
    assert "Shared states" in page and "F1" not in page and "before" not in page
    assert "<li>{a, b}</li>" in page and "<li>{a, b, c}</li>" in page and "{} (nothing mastered)" in page


def test_a_kind_this_page_does_not_know_shows_what_the_graph_gave():
    from graph import reading

    [measure] = reading.measures_of("something_new", [{"measures": {"new_measure": 0.5, "note": "x"}}])
    assert measure.title == "New measure" and reading.show(0.5, measure.form) == "0.50"
    assert reading.show("", "percent") == reading.show(None, "count") == "–"


# --- competencies, standards and files ------------------------------------------------------


@pytest.mark.django_db
def test_competencies_with_their_standards(client, graph):
    assert 'href="/graph/competencies/K"' in client.get("/graph/").content.decode()
    assert 'href="/graph/competencies/K"' in client.get("/graph/structures/cm-K").content.decode()
    page = client.get("/graph/competencies/K").content.decode()
    assert "1 of 2 have a match" in page and "No matching standard was found" in page
    assert "Is part of the broader" in page and "proposed, not reviewed yet" in page
    assert 'href="https://standards.test/1"' in page and "2/3 + 5/4" in page
    assert "5.NF.A.1 builds on" in page and "5.NF.A.1 builds towards" in page
    assert "Our competencies matched to it: c2 (Reducing)" in page
    assert "javascript:" not in page                                          # an address from the data
    assert client.get("/graph/competencies/nope").status_code == 404


@pytest.mark.django_db
def test_links_between_competencies_are_named(client, graph):
    page = client.get("/graph/structures/cm-K").content.decode()
    assert "Common denominator <i>part of the broader</i> 5.NF.A.1" in page and "uuid-1" not in page


@pytest.mark.django_db
def test_download_a_structure_and_its_provenance(client, graph):
    relation = client.get("/graph/structures/pr-pisa-iita-v2/export")
    assert relation.content == RELATION_EXPORT
    assert relation["Content-Disposition"] == 'attachment; filename="pr-pisa-iita-v2.json"'
    matrix = client.get("/graph/structures/qm-T1/export")                     # has an unknown cell
    assert b"i2,NA" in matrix.content and "qm-T1.csv" in matrix["Content-Disposition"]
    provenance = client.get("/graph/structures/qm-T1/provenance")
    assert provenance["Content-Type"].startswith("text/turtle") and b"prov#" in provenance.content
    assert client.get("/graph/structures/nope/export").status_code == 404


@pytest.mark.django_db
def test_a_relation_between_competencies_is_not_offered_as_data_or_file(client, user, graph):
    page = client.get("/graph/structures/pr-K").content.decode()
    assert "Use in a pipeline" not in page and "Download as" not in page and "Download provenance" in page
    assert "<dt>c1</dt><dd>Common denominator</dd>" in page
    refused = client.post("/graph/structures/pr-K/use", follow=True).content.decode()
    assert "can start a pipeline" in refused and not Dataset.objects.filter(owner=user).exists()
    assert "cannot give this file" in client.get("/graph/structures/pr-K/export", follow=True).content.decode()


@pytest.mark.parametrize("latex, text", [
    ("$\\frac{a}{b}$ is", "a/b is"),
    ("$\\frac{(n \\times a)}{(n \\times b)}$", "(n × a)/(n × b)"),
    ("$\\frac{a+b}{c}$", "(a+b)/c"),
    ("*For example, 1/2*", "For example, 1/2"),
    ("costs $5 or $6", "costs $5 or $6"),
    (None, ""),
])
def test_fractions_are_shown_as_text(latex, text):
    from graph.reading import plain_math

    assert plain_math(latex) == text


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
def test_use_a_q_matrix(client, user, graph):
    assert "Use in a pipeline" in client.get("/graph/structures/qm-T1-llm").content.decode()
    first = client.post("/graph/structures/qm-T1-llm/use")
    stored = Dataset.objects.get(owner=user)
    assert stored.kind == "q_matrix" and stored.items == ["i1", "i2"] and stored.size == 1
    assert client.post("/graph/structures/qm-T1-llm/use").url == first.url      # found again without a hash
    refused = client.post("/graph/structures/qm-T1/use", follow=True).content.decode()
    assert "unknown cells" in refused and Dataset.objects.count() == 1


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
