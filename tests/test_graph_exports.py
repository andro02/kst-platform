"""Structures exported from the knowledge graph go into R and Python packages unchanged.

This is task T11 of the graph project, checked on real exports made with the
graph's own tool (examples/graph-exports/README.md).
"""

import json
from pathlib import Path

import pytest

from conftest import requires_learning_spaces, requires_r
from ksplatform import KnowledgeStructure, PrerequisiteRelation, ResponseDataset, run_analysis
from ksplatform.__main__ import main as cli
from ksplatform.pipelines import run_pipeline

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
EXPORTS = EXAMPLES / "graph-exports"

# content hashes printed by the graph's `tools/export.py <id> --hash`
GRAPH_HASHES = {
    "pr-pisa-iita-v2": "4758c49c8ab943466532820880489a96675929b48391f5fe5f837bd7c5c5bafe",
    "pr-chain-iita-v2": "07dee161de60e5f3f4aa74b568c69667d808bf6d71646909ccde25d66e00e20f",
    "ks-pisa-iita-v2": "6d17fadbdca8517e88207ffca8ee0f914ddf242e7c0aa5016d20a2bcaa6f2595",
}
RELATIONS = ["pr-pisa-iita-v2", "pr-chain-iita-v2"]

SPACE_BUILDERS = ["kst.space", "daks.space", pytest.param("learning_spaces.space", marks=requires_learning_spaces)]
RELATION_BUILDERS = ["kst.relation", "daks.relation"]


def load(name):
    payload = json.loads((EXPORTS / f"{name}.json").read_text(encoding="utf-8"))
    cls = KnowledgeStructure if "states" in payload else PrerequisiteRelation
    return cls.from_payload(payload)


@pytest.mark.parametrize("name", GRAPH_HASHES)
def test_platform_reads_exports_with_the_graphs_hash(name):
    assert load(name).content_hash == GRAPH_HASHES[name]


@requires_r
@pytest.mark.parametrize("to_relation", RELATION_BUILDERS)
@pytest.mark.parametrize("to_space", SPACE_BUILDERS)
@pytest.mark.parametrize("name", RELATIONS)
def test_relation_survives_the_round_trip_through_packages(name, to_space, to_relation):
    relation = load(name)
    space = KnowledgeStructure.from_payload(run_analysis(to_space, {"relation": relation}).result)
    back = PrerequisiteRelation.from_payload(run_analysis(to_relation, {"structure": space}).result)
    # the package gives back the relation it got (as a closure; the export is already closed)
    closure = PrerequisiteRelation(relation.items, sorted(relation.transitive_closure()))
    assert closure.content_hash == relation.content_hash == GRAPH_HASHES[name]
    assert back.content_hash == GRAPH_HASHES[name]


@requires_r
@pytest.mark.parametrize("to_space", SPACE_BUILDERS)
@pytest.mark.parametrize("to_relation", RELATION_BUILDERS)
def test_exported_space_survives_the_round_trip_through_packages(to_relation, to_space):
    space = load("ks-pisa-iita-v2")
    relation = PrerequisiteRelation.from_payload(run_analysis(to_relation, {"structure": space}).result)
    again = KnowledgeStructure.from_payload(run_analysis(to_space, {"relation": relation}).result)
    assert again.content_hash == GRAPH_HASHES["ks-pisa-iita-v2"]


@requires_r
def test_exported_relation_is_the_space_of_the_exported_space():
    space = KnowledgeStructure.from_payload(run_analysis("kst.space", {"relation": load("pr-pisa-iita-v2")}).result)
    assert space.content_hash == GRAPH_HASHES["ks-pisa-iita-v2"]


@requires_r
def test_a_pipeline_can_start_from_a_graph_export():
    spec = json.loads((EXAMPLES / "pipelines" / "from-graph.json").read_text())
    pisa = ResponseDataset.from_csv_file(EXAMPLES / "data" / "pisa.csv")
    run = run_pipeline(spec, {"relation": load("pr-pisa-iita-v2"), "responses": pisa})
    assert run.steps["space"].input_hashes == {"relation": GRAPH_HASHES["pr-pisa-iita-v2"]}
    assert run.steps["fit"].input_hashes["structure"] == GRAPH_HASHES["ks-pisa-iita-v2"]
    assert -1 <= run.steps["fit"].result["gamma"] <= 1
    assert run.steps["assess"].result["n_respondents"] == 340


@requires_r
def test_command_line_run_from_a_graph_export(tmp_path):
    out = tmp_path / "run.json"
    cli(["run", str(EXAMPLES / "pipelines" / "from-graph.json"),
         "--data", f"relation={EXPORTS / 'pr-pisa-iita-v2.json'}",
         "--data", f"responses={EXAMPLES / 'data' / 'pisa.csv'}", "--out", str(out)])
    steps = json.loads(out.read_text())["steps"]
    assert steps["space"]["input_hashes"]["relation"] == GRAPH_HASHES["pr-pisa-iita-v2"]
