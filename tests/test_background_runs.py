"""Runs nobody waits for: the queue, the worker, and what the pages say meanwhile."""

import json
import threading

import pytest

from conftest import EXAMPLES, requires_r
from runs import services
from runs.management.commands.run_worker import Command
from runs.models import Dataset, PipelineRun

pytestmark = pytest.mark.django_db
ITA = {"id": "ita", "analysis": "pks.ita", "inputs": {"responses": "data.responses"}}
SPACE = {"id": "space", "analysis": "kst.space", "inputs": {"relation": "ita"}}
SPEC = {"steps": [ITA, SPACE]}


@pytest.fixture
def data(user):
    stored = services.store_dataset(user, "chain", (EXAMPLES / "chain_example.csv").read_bytes(), "chain.csv")
    return {"responses": str(stored.pk)}


def post(client, data, **more):
    return client.post("/api/runs", json.dumps({"spec": SPEC, "data": data, **more}), content_type="application/json")


@requires_r
def test_a_queued_run_becomes_the_same_as_one_that_was_waited_for(client, user, data, settings):
    settings.RUNS_IN_BACKGROUND = True
    answer = post(client, data, background=True)
    assert answer.status_code == 202 and answer.json()["status"] == "queued" and answer.json()["results"] == {}

    services.execute(services.claim())
    assert services.claim() is None
    queued = client.get(f"/api/runs/{answer.json()['id']}").json()
    waited = post(client, data).json()
    assert queued["status"] == waited["status"] == "succeeded"
    assert {k: v["result"] for k, v in queued["results"].items()} == {k: v["result"] for k, v in waited["results"].items()}


@requires_r
def test_without_a_worker_or_without_asking_the_answer_is_the_finished_run(client, data, settings):
    assert post(client, data, background=True).status_code == 201           # no worker
    settings.RUNS_IN_BACKGROUND = True
    assert post(client, data).json()["status"] == "succeeded"               # MCP and the graph do not ask


def test_an_invalid_pipeline_is_refused_at_once_and_not_queued(client, data, settings):
    settings.RUNS_IN_BACKGROUND = True
    answer = client.post("/api/runs", json.dumps({"spec": {"steps": [SPACE]}, "data": data, "background": True}),
                         content_type="application/json")
    assert answer.status_code == 400 and answer.json()["problems"] and not PipelineRun.objects.exists()


def test_steps_are_stored_and_shown_as_they_finish(client, user, data, monkeypatch):
    run, seen = services.submit(user, SPEC, data), []
    assert "Waiting." in client.get(f"/runs/{run.pk}").content.decode()

    def analysis(id, inputs, params):
        page = client.get(f"/runs/{run.pk}").content.decode()
        seen.append((client.get("/runs/activity").json()["runs"][0]["done"], "Running, " in page, f'data-live="{run.pk}:running' in page))
        return real(id, inputs, params) if id == "pks.ita" else broken()

    def broken():
        raise RuntimeError("no luck")

    from ksplatform import pipelines
    from ksplatform.analyses import AnalysisRun
    real = lambda id, inputs, params: AnalysisRun(  # noqa: E731
        id, "pks", "ita", "prerequisite_relation", {}, {}, "2026-12-28T10:00:00+00:00", "2026-12-28T10:00:01+00:00",
        {"r_version": "4", "packages": {}}, {"items": ["a", "b"], "pairs": [["a", "b"]], "relation_form": "as_given"})
    monkeypatch.setattr(pipelines, "run_analysis", analysis)
    services.execute(services.claim())
    assert seen == [(0, True, True), (1, True, True)]
    run.refresh_from_db()
    assert (run.status, run.failed_step, run.error, run.step_runs.count()) == ("failed", "space", "no luck", 1)


def test_a_run_that_was_interrupted_starts_again(user, data):
    run = services.submit(user, SPEC, data)
    assert services.claim().pk == run.pk and services.claim() is None
    assert services.requeue_interrupted() == 1 and services.claim().pk == run.pk


def test_a_fault_of_the_platform_does_not_leave_a_run_running(user, data, monkeypatch):
    run = services.submit(user, SPEC, data)
    Dataset.objects.all().delete()
    services.execute(services.claim())
    run.refresh_from_db()
    assert run.status == "failed" and "no dataset" in run.error
    monkeypatch.setattr(services, "_prepare", lambda *a: 1 / 0)
    services.execute(run)
    assert "Unexpected error: ZeroDivisionError" in run.error


def test_what_finished_is_new_until_its_owner_looks(client, other_user, user, data):
    run = services.submit(user, SPEC, data)
    assert client.get("/runs/activity").json() | {"runs": 0} == {"active": 1, "new": 0, "runs": 0}
    assert 'data-active="1"' in client.get("/data").content.decode()
    PipelineRun.objects.update(status="succeeded")
    assert 'data-new="1"' in client.get("/data").content.decode()

    from django.test import Client
    stranger = Client()
    stranger.force_login(other_user)
    assert stranger.get("/runs/activity").json() == {"active": 0, "new": 0, "runs": []}
    assert Client().get("/runs/activity").status_code == 401

    first, second = (client.get("/runs").content.decode() for _ in range(2))
    assert 'class="new"' in first and 'data-new="0"' in first and 'class="new"' not in second
    PipelineRun.objects.update(seen_at=None)
    client.get(f"/runs/{run.pk}")
    assert client.get("/runs/activity").json()["new"] == 0


@requires_r
@pytest.mark.django_db(transaction=True)
def test_the_worker_runs_what_is_queued(user, data, monkeypatch):
    runs = [services.submit(user, SPEC, data) for _ in range(4)]
    done = threading.Event()

    class Stop(BaseException):
        pass

    real = services.claim

    def claim():
        claimed = real()
        if claimed is None:
            done.set()
            raise Stop
        return claimed

    monkeypatch.setattr(services, "claim", claim)
    with pytest.raises(Stop):
        Command().work(at_once=1)
    assert done.is_set() and {PipelineRun.objects.get(pk=r.pk).status for r in runs} == {"succeeded"}
