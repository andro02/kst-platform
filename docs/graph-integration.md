# Integration with the knowledge graph

The platform is used by the research group's knowledge graph project
([dddvnilo/knowledge-graph-storage](https://github.com/dddvnilo/knowledge-graph-storage)).
The graph side owns the conversion; the platform does not know about RDF,
the ontology or Virtuoso.

## The boundary is JSON, in both directions

| Direction | What crosses | Produced by | Read by |
|---|---|---|---|
| platform → graph | a run: `AnalysisRun.to_dict()` saved as JSON | platform | `ksgraph/platform_run.py` (graph side) |
| graph → platform | a structure in the platform's payload form: `{items, pairs, relation_form}` or `{items, states}` | `tools/export.py` (graph side) | `PrerequisiteRelation.from_payload`, `KnowledgeStructure.from_payload` |

Analyses the graph accepts today: `daks.iita` (prerequisite relation, derived
from data) and `kst.space` (knowledge space, transformation). Other analyses
with the same output kinds (`pks.ita`, `learning_spaces.iita`, `daks.space`,
`learning_spaces.space`) produce runs of the same form, so the graph side only
needs to list them in its adapter. Fit results
(`kst.validate`, `pks.blim`) stay outside the graph for now.

## The contract: do not change without telling the graph side

The graph project imports this code in a test
(`ksgraph/tests/test_platform_contract.py`) and fails if any of these change:

- the fields of `AnalysisRun` it reads: `analysis_id`, `package`, `params`,
  `input_hashes`, `started_at`, `finished_at`, `environment`, `result`;
- how `content_hash` is computed for `PrerequisiteRelation` and
  `KnowledgeStructure` (the graph recomputes and compares them);
- the inputs and output kind of `daks.iita` and `kst.space`;
- the payload form of relations and structures.

Adding fields, analyses or input kinds is safe. Renaming or removing any of
the above is a breaking change: agree it with the graph side first.

## How the graph project includes the platform

The graph project expects the platform at `platform/` in its repository
(its tools run analyses through `platform/docker-compose.yml`). This
repository is included there as a git submodule at that path, so the graph
side keeps working while the platform has its own repository and history.

## Earlier proposal

`graph-package-proposal.md` proposed a separate package format. The graph
side chose to read the platform's own run JSON instead, which needs no extra
format on the platform; the proposal is kept for the record.
