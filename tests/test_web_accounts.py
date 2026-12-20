"""Accounts: who may ask, what each person sees, keys for services, saved pipelines."""

import json
from pathlib import Path

import pytest
from django.test import Client

from conftest import PASSWORD, requires_r
from runs import services
from runs.models import ApiToken, Dataset, PipelineRun, SavedPipeline

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
CHAIN = EXAMPLES / "data" / "chain_example.csv"
DERIVE = {"steps": [{"id": "derive", "analysis": "daks.iita", "inputs": {"responses": "data.responses"}}]}


def store(owner, path=CHAIN, name="chain"):
    return services.store_dataset(owner=owner, name=name, raw=path.read_bytes(), filename=path.name)


def post_json(client, url, body, **headers):
    return client.post(url, json.dumps(body), content_type="application/json", headers=headers)


# --- who may ask -----------------------------------------------------------------------------


@pytest.mark.django_db
def test_the_catalogue_is_open_to_everyone(anonymous_client):
    assert anonymous_client.get("/api/catalogue").status_code == 200
    assert anonymous_client.get("/api/analyses/daks.iita").status_code == 200


@pytest.mark.django_db
@pytest.mark.parametrize("url", ["/api/datasets", "/api/runs", "/api/pipelines/saved"])
def test_everything_else_needs_a_person(anonymous_client, url):
    response = anonymous_client.get(url)
    assert response.status_code == 401
    assert "Token" in response.json()["error"]


@pytest.mark.django_db
@pytest.mark.parametrize("url", ["/", "/data", "/runs", "/pipelines/new", "/pipelines/saved", "/account"])
def test_pages_send_strangers_to_sign_in(anonymous_client, url):
    response = anonymous_client.get(url)
    assert response.status_code == 302 and response.url.startswith("/account/sign-in")


@pytest.mark.django_db
def test_create_an_account_and_sign_in(anonymous_client, django_user_model):
    response = anonymous_client.post("/account/new", {
        "username": "milica", "password1": PASSWORD, "password2": PASSWORD,
    })
    assert response.status_code == 302 and response.url == "/data"
    assert django_user_model.objects.filter(username="milica").exists()
    assert anonymous_client.get("/data").status_code == 200   # signed in right away

    anonymous_client.post("/account/sign-out")
    assert anonymous_client.get("/data").status_code == 302
    response = anonymous_client.post("/account/sign-in", {"username": "milica", "password": PASSWORD})
    assert response.status_code == 302
    assert anonymous_client.get("/data").status_code == 200


@pytest.mark.django_db
def test_a_wrong_password_says_so(anonymous_client, user):
    page = anonymous_client.post("/account/sign-in", {"username": user.username, "password": "nope"})
    assert "not right" in page.content.decode()


# --- what each person sees -----------------------------------------------------------------


@pytest.mark.django_db
def test_people_see_only_their_own_data(client, user, other_user):
    mine, theirs = store(user, name="mine"), store(other_user, name="theirs")
    names = [d["name"] for d in client.get("/api/datasets").json()["datasets"]]
    assert names == ["mine"]
    assert client.get(f"/api/datasets/{theirs.pk}").status_code == 404
    assert client.get(f"/api/datasets/{theirs.pk}/content").status_code == 404
    assert "theirs" not in client.get("/data").content.decode()
    assert client.get(f"/api/datasets/{mine.pk}").status_code == 200


@pytest.mark.django_db
def test_someone_elses_dataset_cannot_be_used_in_a_pipeline(client, other_user):
    theirs = store(other_user)
    response = post_json(client, "/api/pipelines/check", {"spec": DERIVE, "data": {"responses": str(theirs.pk)}})
    assert response.status_code == 400
    assert any(str(theirs.pk) in problem for problem in response.json()["problems"])


@requires_r
@pytest.mark.django_db
def test_runs_belong_to_who_started_them(client, user, other_user):
    theirs = services.run(other_user, DERIVE, {"responses": str(store(other_user).pk)})
    mine = post_json(client, "/api/runs", {"spec": DERIVE, "data": {"responses": str(store(user).pk)}})
    assert mine.status_code == 201
    assert PipelineRun.objects.get(pk=mine.json()["id"]).owner == user
    assert [r["id"] for r in client.get("/api/runs").json()["runs"]] == [mine.json()["id"]]
    assert client.get(f"/api/runs/{theirs.pk}").status_code == 404
    assert client.get(f"/api/runs/{theirs.pk}/steps/derive").status_code == 404
    assert client.get(f"/runs/{theirs.pk}").status_code == 404


# --- keys for services --------------------------------------------------------------------


@pytest.mark.django_db
def test_a_service_signs_in_with_a_key(anonymous_client, user, other_user):
    store(user, name="mine")
    store(other_user, name="theirs")
    key = ApiToken.issue(user).key
    response = anonymous_client.get("/api/datasets", headers={"Authorization": f"Token {key}"})
    assert [d["name"] for d in response.json()["datasets"]] == ["mine"]


@pytest.mark.django_db
def test_a_service_changes_data_without_a_csrf_token(user):
    key = ApiToken.issue(user).key
    strict = Client(enforce_csrf_checks=True)
    upload = strict.post("/api/datasets", {"file": CHAIN.open("rb")}, headers={"Authorization": f"Token {key}"})
    assert upload.status_code == 201
    assert Dataset.objects.get().owner == user


@pytest.mark.django_db
@pytest.mark.parametrize("header", ["Token wrong", "Token ", "Bearer something"])
def test_a_wrong_key_is_refused(anonymous_client, user, header):
    ApiToken.issue(user)
    assert anonymous_client.get("/api/datasets", headers={"Authorization": header}).status_code == 401


@pytest.mark.django_db
def test_a_new_key_replaces_the_old_one(anonymous_client, user):
    old = ApiToken.issue(user).key
    new = ApiToken.issue(user).key
    assert old != new and len(new) == 64
    assert anonymous_client.get("/api/runs", headers={"Authorization": f"Token {old}"}).status_code == 401
    assert anonymous_client.get("/api/runs", headers={"Authorization": f"Token {new}"}).status_code == 200


@pytest.mark.django_db
def test_the_account_page_shows_a_new_key_once(client, user):
    assert "Make a key" in client.get("/account").content.decode()
    page = client.post("/account").content.decode()
    key = ApiToken.objects.get(user=user).key
    assert key in page
    assert key not in client.get("/account").content.decode()
    assert "Replace the key" in client.get("/account").content.decode()


@pytest.mark.django_db
def test_a_browser_must_send_the_csrf_token(user):
    strict = Client(enforce_csrf_checks=True)
    strict.force_login(user)
    refused = post_json(strict, "/api/pipelines/check", {"spec": DERIVE, "data": {}})
    assert refused.status_code == 403 and "CSRF" in refused.json()["error"]

    strict.get("/pipelines/new")                       # the page sets the CSRF cookie
    token = strict.cookies["csrftoken"].value
    allowed = post_json(strict, "/api/pipelines/check", {"spec": DERIVE, "data": {}}, **{"X-CSRFToken": token})
    assert allowed.status_code == 200


# --- saved pipelines ----------------------------------------------------------------------


@pytest.mark.django_db
def test_save_list_open_and_delete_a_pipeline(client, user, other_user):
    saved = post_json(client, "/api/pipelines/saved", {"name": "Derive", "spec": DERIVE})
    assert saved.status_code == 201
    body = saved.json()
    assert body["name"] == "Derive" and body["data_inputs"] == ["responses"]
    assert body["spec"]["steps"][0]["analysis"] == "daks.iita"

    services.save_pipeline(other_user, "Someone else's", DERIVE)
    listed = client.get("/api/pipelines/saved").json()["pipelines"]
    assert [p["name"] for p in listed] == ["Derive"]

    assert client.get(f"/api/pipelines/saved/{body['id']}").json()["name"] == "Derive"
    assert client.delete(f"/api/pipelines/saved/{body['id']}").status_code == 200
    assert client.get(f"/api/pipelines/saved/{body['id']}").status_code == 404


@pytest.mark.django_db
def test_saving_under_the_same_name_replaces(client):
    post_json(client, "/api/pipelines/saved", {"name": "Mine", "spec": DERIVE})
    longer = {"steps": DERIVE["steps"] + [
        {"id": "space", "analysis": "kst.space", "inputs": {"relation": "derive"}}]}
    post_json(client, "/api/pipelines/saved", {"name": "Mine", "spec": longer})
    assert SavedPipeline.objects.count() == 1
    assert len(SavedPipeline.objects.get().spec["steps"]) == 2


@pytest.mark.django_db
@pytest.mark.parametrize("body, problem", [
    ({"name": "", "spec": DERIVE}, "name"),
    ({"name": "Empty", "spec": {"steps": []}}, "at least one step"),
    ({"name": "Unknown", "spec": {"steps": [{"id": "x", "analysis": "nope.nothing",
                                             "inputs": {"responses": "data.responses"}}]}}, "nope.nothing"),
    ({"name": "Broken link", "spec": {"steps": [{"id": "s", "analysis": "kst.space",
                                                 "inputs": {"relation": "missing"}}]}}, "missing"),
])
def test_an_invalid_pipeline_is_not_saved(client, body, problem):
    response = post_json(client, "/api/pipelines/saved", body)
    assert response.status_code == 400
    assert any(problem in text for text in response.json()["problems"])
    assert SavedPipeline.objects.count() == 0


@pytest.mark.django_db
def test_someone_elses_saved_pipeline_is_not_found(client, user, other_user):
    store(user)
    theirs = services.save_pipeline(other_user, "Theirs", DERIVE)
    assert client.get(f"/api/pipelines/saved/{theirs.pk}").status_code == 404
    assert client.delete(f"/api/pipelines/saved/{theirs.pk}").status_code == 404
    assert client.post(f"/pipelines/saved/{theirs.pk}/delete").status_code == 404
    page = client.get(f"/pipelines/new?saved={theirs.pk}").content.decode()
    config = json.loads(page.split('id="builder-config" type="application/json">')[1].split("</script>")[0])
    assert config["saved"] is None and "Theirs" not in page


@pytest.mark.django_db
def test_the_builder_opens_a_saved_pipeline(client, user):
    saved = services.save_pipeline(user, "Derive", DERIVE)
    store(user)
    page = client.get(f"/pipelines/new?saved={saved.pk}").content.decode()
    config = json.loads(page.split('id="builder-config" type="application/json">')[1].split("</script>")[0])
    assert config["saved"]["spec"] == DERIVE and config["saved"]["data_inputs"] == ["responses"]
    assert "<h1>Derive</h1>" in page
    assert "Derive" in client.get("/pipelines/saved").content.decode()


@requires_r
@pytest.mark.django_db
def test_save_a_runs_pipeline_from_its_page(client, user):
    pipeline_run = services.run(user, DERIVE, {"responses": str(store(user).pk)})
    response = client.post(f"/runs/{pipeline_run.pk}/save", {"name": "From a run"}, follow=True)
    assert "Saved as" in response.content.decode()
    assert SavedPipeline.objects.get(owner=user).spec == DERIVE
