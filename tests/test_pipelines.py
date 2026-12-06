"""Pipelines: checked as a whole before running, only valid next steps offered."""

import json
from pathlib import Path

import pytest

import ksplatform.pipelines as pipelines
from conftest import requires_pks_predict, requires_r
from ksplatform import KnowledgeStructure, PrerequisiteRelation, ResponseDataset
from ksplatform.__main__ import main as cli
from ksplatform.pipelines import PipelineError, PipelineStepError, next_options, run_pipeline, validate

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "pipelines" / "derive-check-assess.json"
DATA = Path(__file__).resolve().parents[1] / "examples" / "data" / "chain_example.csv"
RESPONSES = {"responses": "responses"}


def step(step_id, analysis, params=None, **inputs):
    return {"id": step_id, "analysis": analysis, "params": params or {}, "inputs": inputs}


DERIVE = step("derive", "daks.iita", {"version": 2}, responses="data.responses")
SPACE = step("space", "kst.space", relation="derive")
FIT = step("fit", "kst.validate", structure="space", responses="data.responses")


def offered(steps, data_kinds=RESPONSES):
    return {option["analysis"] for option in next_options(steps, data_kinds)}


def offered_steps(steps, data_kinds=RESPONSES):
    """Categories offered: robust to new packages being added for a step."""
    return {option["category"] for option in next_options(steps, data_kinds)}


# --- what can come next -------------------------------------------------------

def test_with_only_responses_only_derivation_is_offered():
    assert offered_steps([]) == {"derive_structure"}
    assert "daks.iita" in offered([])


def test_each_step_unlocks_the_analyses_that_need_its_output():
    assert offered_steps([DERIVE]) == {"derive_structure", "build_structure"}
    assert offered_steps([DERIVE, SPACE]) == {"derive_structure", "build_structure", "data_fit", "assessment"}
    assert offered([DERIVE, SPACE]) >= {"kst.validate", "pks.blim", "kst.assess", "pks.assess"}


def test_a_relation_from_the_graph_can_start_a_pipeline():
    assert offered_steps([], {"relation": "prerequisite_relation"}) == {"build_structure"}
    assert "kst.space" in offered([], {"relation": "prerequisite_relation"})


def test_options_name_the_sources_latest_first():
    space2 = step("space2", "kst.space", relation="derive")
    option = next(o for o in next_options([DERIVE, SPACE, space2], RESPONSES) if o["analysis"] == "kst.validate")
    assert option["sources"] == {"structure": ["space2", "space"], "responses": ["data.responses"]}


def test_non_chainable_outputs_are_never_offered_as_sources():
    options = next_options([DERIVE, SPACE, FIT], RESPONSES)
    assert all("fit" not in sources for o in options for sources in o["sources"].values())


# --- checking the whole pipeline -------------------------------------------------

def test_example_pipeline_is_valid():
    assert validate(json.loads(EXAMPLE.read_text()), RESPONSES) == []


@pytest.mark.parametrize(
    "steps, message",
    [
        ([], "non-empty list of steps"),
        ([DERIVE, DERIVE], "used twice"),
        ([step("x", "nope.nothing")], "Unknown analysis"),
        ([step("derive", "daks.iita", {"version": 9}, responses="data.responses")], "one of"),
        ([step("space", "kst.space")], "needs input(s) relation"),
        ([step("derive", "daks.iita", responses="data.responses", extra="data.responses")], "has no input(s) extra"),
        ([step("derive", "daks.iita", responses="data.missing")], "which is no data input"),
        ([SPACE, DERIVE], "which is no earlier step"),
        ([step("space", "kst.space", relation="data.responses")], "needs prerequisite_relation"),
        ([DERIVE, step("fit", "kst.validate", structure="derive", responses="data.responses")],
         "needs knowledge_structure, but 'derive' gives prerequisite_relation"),
        ([step("data.x", "daks.iita", responses="data.responses")], "needs an id"),
    ],
)
def test_invalid_pipelines_are_explained(steps, message):
    problems = validate({"steps": steps}, RESPONSES)
    assert any(message in problem for problem in problems), problems


def test_nothing_runs_when_any_step_is_invalid(monkeypatch):
    calls = []
    monkeypatch.setattr(pipelines, "run_analysis", lambda *args, **kwargs: calls.append(args))
    broken = {"steps": [DERIVE, SPACE, step("fit", "kst.validate", structure="derive", responses="data.responses")]}
    with pytest.raises(PipelineError, match="cannot run"):
        run_pipeline(broken, {"responses": ResponseDataset.from_csv_file(DATA)})
    assert calls == []


# --- running ---------------------------------------------------------------------

@requires_r
@requires_pks_predict
def test_example_pipeline_runs_and_chains_provenance(chain_dataset):
    run = run_pipeline(json.loads(EXAMPLE.read_text()), {"responses": chain_dataset})
    assert list(run.steps) == ["derive", "space", "fit", "blim", "assess"]

    relation = PrerequisiteRelation.from_payload(run.steps["derive"].result)
    structure = KnowledgeStructure.from_payload(run.steps["space"].result)
    # every step records the exact output of the step before it as its input
    assert run.steps["space"].input_hashes == {"relation": relation.content_hash}
    assert run.steps["fit"].input_hashes["structure"] == structure.content_hash
    assert run.steps["assess"].input_hashes["responses"] == chain_dataset.content_hash
    assert run.steps["fit"].result["gamma"] > 0.8
    json.dumps(run.to_dict())


@requires_r
def test_a_failing_step_reports_what_finished_before_it():
    relation = PrerequisiteRelation(["a", "b", "c", "d"], [("a", "b")])
    other_items = ResponseDataset.from_csv_bytes(b"x,y\n1,0\n0,1\n")
    spec = {"steps": [SPACE | {"inputs": {"relation": "data.relation"}},
                      step("fit", "kst.validate", structure="space", responses="data.responses")]}
    with pytest.raises(PipelineStepError, match="Step 'fit' failed") as caught:
        run_pipeline(spec, {"relation": relation, "responses": other_items})
    assert list(caught.value.completed) == ["space"]


# --- command line ------------------------------------------------------------------

def test_command_line_check(capsys):
    with pytest.raises(SystemExit) as exit_:
        cli(["check", str(EXAMPLE), "--data", f"responses={DATA}"])
    assert exit_.value.code == 0
    assert "ok: 5 steps can run" in capsys.readouterr().out


@requires_r
@requires_pks_predict
def test_command_line_run(tmp_path, capsys):
    out = tmp_path / "run.json"
    cli(["run", str(EXAMPLE), "--data", f"responses={DATA}", "--out", str(out)])
    assert list(json.loads(out.read_text())["steps"]) == ["derive", "space", "fit", "blim", "assess"]
    assert "assess: pks.assess" in capsys.readouterr().out
