"""Stored data on the pages: what a file holds, student labels and who sees them."""

import csv
import io
import json

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from conftest import requires_r
from runs import services
from runs.models import ApiToken, Dataset

LABELLED = ("šifra;a;b;c\n" + "".join(f"M-{i:03d};{row}\n" for i, row in enumerate(
    ["1;0;0", "1;1;0", "1;1;1", "0;0;0", "1;0;0", "1;1;1", "0;1;0", "1;0;1"], start=1))).encode()
PIPELINE = {"steps": [
    {"id": "derive", "analysis": "daks.iita", "inputs": {"responses": "data.responses"}},
    {"id": "space", "analysis": "kst.space", "inputs": {"relation": "derive"}},
    {"id": "assess", "analysis": "kst.assess", "inputs": {"structure": "space", "responses": "data.responses"}}]}


@pytest.fixture
def labelled(user):
    return services.store_dataset(owner=user, name="Fractions", raw=LABELLED, filename="fractions.csv")


@pytest.mark.django_db
def test_uploading_shows_how_the_file_was_read(client, user):
    page = client.post("/data", {"file": SimpleUploadedFile("test.csv", LABELLED)}, follow=True)
    text = page.content.decode()
    assert page.redirect_chain[-1][0] == f"/data/{Dataset.objects.get().pk}"
    assert "separated by semicolons" in text and "visible only to you" in text
    assert "M-003" in text and "75.0 %" in text                                 # item a


@pytest.mark.django_db
def test_an_upload_that_fails_says_where(client):
    page = client.post("/data", {"file": SimpleUploadedFile("x.csv", b"a;b\n1;0\n1;\n")}).content.decode()
    assert "Line 3, column b: the cell is empty" in page and not Dataset.objects.exists()


@pytest.mark.django_db
def test_download_with_and_without_labels(client, labelled):
    plain = client.get(f"/data/{labelled.pk}/file")
    assert plain.content.startswith(b"a,b,c\n1,0,0\n") and 'filename="Fractions.csv"' in plain["Content-Disposition"]
    rows = list(csv.reader(io.StringIO(client.get(f"/data/{labelled.pk}/file?labels=1").content.decode("utf-8-sig"))))
    assert rows[0] == ["šifra", "a", "b", "c"] and rows[1] == ["M-001", "1", "0", "0"]


@pytest.mark.django_db
def test_structures_are_drawn(client, user):
    for name, body in (("r", {"items": ["a", "b"], "pairs": [["a", "b"]]}),
                       ("s", {"items": ["a", "b"], "states": [[0, 0], [1, 0], [1, 1]]})):
        stored = services.store_dataset(owner=user, name=name, raw=json.dumps(body).encode(), filename="x.json")
        assert 'class="hasse' in client.get(f"/data/{stored.pk}").content.decode()


@requires_r
@pytest.mark.django_db
def test_results_name_the_students_for_their_owner_only(client, anonymous_client, user, other_user, labelled):
    run = services.run(user, PIPELINE, {"responses": str(labelled.pk)})
    assert "M-008" in client.get(f"/runs/{run.pk}").content.decode()
    rows = list(csv.DictReader(io.StringIO(
        client.get(f"/runs/{run.pk}/steps/assess/students.csv").content.decode("utf-8-sig"))))
    assert len(rows) == 8 and rows[2]["student"] == "M-003" and rows[2]["knows"].split()[0] == "a"
    assert client.get(f"/runs/{run.pk}/steps/derive/students.csv").status_code == 404

    # nothing the API says holds a label: not to the owner's own key, not to the graph's service
    service = other_user
    from django.contrib.auth.models import Permission
    service.user_permissions.add(Permission.objects.get(codename="read_all"))
    for who in (user, service):
        auth = {"Authorization": f"Token {ApiToken.issue(who).key}"}
        for url in ("/api/datasets", f"/api/datasets/{labelled.pk}", f"/api/datasets/{labelled.pk}/content",
                    f"/api/runs/{run.pk}", f"/api/runs/{run.pk}/steps/assess"):
            answer = anonymous_client.get(url, headers=auth)
            assert answer.status_code == 200 and b"M-0" not in answer.content, url

    client.force_login(service)                              # nor do someone else's pages
    for url in (f"/data/{labelled.pk}", f"/data/{labelled.pk}/file", f"/runs/{run.pk}/steps/assess/students.csv"):
        assert client.get(url).status_code == 404


@pytest.mark.django_db
def test_labels_can_be_deleted(client, labelled):
    page = client.post(f"/data/{labelled.pk}/labels/remove", follow=True).content.decode()
    labelled.refresh_from_db()
    assert labelled.respondent_labels == [] and "M-001" not in page
    assert client.get(f"/data/{labelled.pk}/labels/remove").status_code == 405


@requires_r
@pytest.mark.django_db
def test_repeated_steps_are_pointed_out_but_run(client, user, labelled, settings):
    spec = {"steps": [PIPELINE["steps"][0], {**PIPELINE["steps"][0], "id": "again"},
                      {**PIPELINE["steps"][0], "id": "python", "analysis": "learning_spaces.iita"}]}
    data = {"responses": str(labelled.pk)}
    checked = client.post("/api/pipelines/check", {"spec": spec, "data": data}, content_type="application/json").json()
    assert checked["ok"] and "Steps 1 and 2 are the same" in checked["warnings"][0]
    settings.KG_API_URL = "http://graph.test"
    page = client.get(f"/runs/{services.run(user, spec, data).pk}").content.decode()
    assert "Steps 1 and 2 are the same" in page
    assert "does not take results of learning_spaces.iita. daks.iita gives the same result" in page
