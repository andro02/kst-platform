"""Pages for people: data, pipeline builder, runs, and the drawings of structures."""

import json
import os
import shutil
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from conftest import requires_r
from runs import services
from runs.models import Dataset
from ui.diagrams import relation_diagram, structure_diagram

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
PISA = EXAMPLES / "data" / "pisa.csv"


def store(owner, path: Path, name: str):
    return services.store_dataset(owner=owner, name=name, raw=path.read_bytes(), filename=path.name)


# --- diagrams ---------------------------------------------------------------------------

def test_relation_diagram_draws_only_direct_links():
    svg = relation_diagram(list("abcd"), [["a", "b"], ["a", "c"], ["b", "c"]])
    assert svg.count("<line") == 2       # a-b and b-c; a-c is implied
    assert svg.count("<rect") == 4       # d is drawn too, on its own


def test_equivalent_items_are_one_node():
    svg = relation_diagram(list("abc"), [["a", "b"], ["b", "a"], ["b", "c"]])
    assert "a = b" in svg and svg.count("<rect") == 2


def test_structure_diagram_and_its_limit():
    states = [[0, 0], [1, 0], [0, 1], [1, 1]]
    svg = structure_diagram(["a", "b"], states)
    assert svg.count("<rect") == 4 and svg.count("<line") == 4 and "∅" in svg
    assert structure_diagram(["a", "b"], states, limit=3) is None


def test_labels_are_escaped():
    assert "<script>" not in relation_diagram(["<script>"], [])


# --- pages ------------------------------------------------------------------------------

@pytest.mark.django_db
def test_empty_platform_sends_people_to_upload(client):
    assert client.get("/").url == "/data"
    assert "Upload a file" in client.get("/pipelines/new").content.decode()


@pytest.mark.django_db
def test_upload_through_the_page(client):
    response = client.post("/data", {"file": SimpleUploadedFile("pisa.csv", PISA.read_bytes()), "name": "PISA"})
    assert response.status_code == 302 and Dataset.objects.get().name == "PISA"
    page = client.get("/data").content.decode()
    assert "PISA" in page and "340 students" in page


@pytest.mark.django_db
def test_a_bad_upload_says_what_is_wrong(client):
    response = client.post("/data", {"file": SimpleUploadedFile("bad.csv", b"a,b\n1,7\n")})
    assert response.status_code == 200
    assert "bad.csv could not be used" in response.content.decode() and Dataset.objects.count() == 0


@pytest.mark.django_db
def test_builder_page_carries_the_catalogue_and_the_data(client, user):
    store(user, PISA, "PISA")
    page = client.get("/pipelines/new").content.decode()
    config = json.loads(page.split('id="builder-config" type="application/json">')[1].split("</script>")[0])
    assert {a["id"] for g in config["catalogue"] for a in g["analyses"]} >= {"daks.iita", "kst.space"}
    assert config["datasets"][0]["name"] == "PISA"


@requires_r
@pytest.mark.django_db
def test_run_page_shows_every_kind_of_result(client, user):
    dataset = store(user, PISA, "PISA 2003")
    spec = json.loads((EXAMPLES / "pipelines" / "derive-check-assess.json").read_text())
    pipeline_run = services.run(user, spec, {"responses": str(dataset.pk)})
    page = client.get(f"/runs/{pipeline_run.pk}").content.decode()
    assert page.count('class="hasse') == 2                      # relation and space drawn
    assert "Gamma index" in page and "Careless error" in page   # fit measures and BLIM
    assert "Ready to learn" in page and "PISA 2003" in page     # assessment and data
    assert "/api/runs/" in page                                 # step download for the graph
    assert str(pipeline_run.pk) in client.get("/runs").content.decode()


@requires_r
@pytest.mark.django_db
def test_failed_run_page_explains_the_failure(client, user):
    relation = store(user, EXAMPLES / "graph-exports" / "pr-pisa-iita-v2.json", "graph relation")
    chain = store(user, EXAMPLES / "data" / "chain_example.csv", "chain")
    spec = json.loads((EXAMPLES / "pipelines" / "from-graph.json").read_text())
    pipeline_run = services.run(user, spec, {"relation": str(relation.pk), "responses": str(chain.pk)})
    page = client.get(f"/runs/{pipeline_run.pk}").content.decode()
    assert "failed" in page and "same items" in page and "Not run, because an earlier step failed" in page


# --- the whole flow in a real browser ------------------------------------------------------

def _chromium_available() -> bool:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False
    try:
        with sync_playwright() as p:
            p.chromium.launch().close()
        return True
    except Exception:
        return False


@requires_r
@pytest.mark.skipif(shutil.which("Rscript") is None or not _chromium_available(), reason="needs Playwright and Chromium")
@pytest.mark.django_db(transaction=True)
def test_build_and_run_a_pipeline_by_clicking(live_server, user):
    from playwright.sync_api import sync_playwright

    from conftest import PASSWORD

    os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"  # Playwright's sync API runs an event loop
    store(user, PISA, "PISA 2003")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(live_server.url + "/pipelines/new")
        page.wait_for_url("**/account/sign-in**")
        page.fill("input[name=username]", user.username)
        page.fill("input[name=password]", PASSWORD)
        page.click("button:has-text('Sign in')")
        page.wait_for_url("**/pipelines/new")
        for function in ["iita", "kspace", "kvalidate"]:
            page.click(f".choice:has-text('{function}') >> nth=0")
            page.click("text=Add step")
            page.wait_for_function("document.querySelectorAll('.step').length > 0")
        assert page.locator(".step").count() == 3
        page.click("#check")
        page.wait_for_selector("text=Ready to run: 3 steps.")
        page.click("#run")
        page.wait_for_url("**/runs/*", timeout=120_000)
        assert page.locator("svg.hasse").count() == 2
        assert page.locator("text=Gamma index").count() == 1
        page.fill("input[name=name]", "IITA, space, fit")
        page.click("button:has-text('Save pipeline')")
        page.wait_for_selector("text=Saved as")
        page.goto(live_server.url + "/pipelines/saved")
        page.click("text=IITA, space, fit >> nth=0")
        page.wait_for_function("document.querySelectorAll('.step').length === 3")
        browser.close()
