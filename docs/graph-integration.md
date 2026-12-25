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

## Exports go into the packages unchanged

`examples/graph-exports/` holds relations and a space exported with the graph's
`tools/export.py`. `tests/test_graph_exports.py` checks that the platform reads
them with the hash the graph computed, and that they go into kst, DAKS and
learning_spaces and come back unchanged (task T11 of the graph project). A
pipeline can start from an export: `examples/pipelines/from-graph.json`.

## Reading runs over HTTP

The graph's import (`ksgraph/platform_import.py`) reads runs and datasets from
the platform's API (`GET /api/runs/<id>`, `/api/datasets/<id>` and
`/content`). Since accounts were added, these answer only for the person who
owns them, so the import sends that person's key:

```
Authorization: Token <key>
```

The key (64 hexadecimal characters) belongs to a service account made with
`python web/manage.py service_key`: it may read any run, step and dataset by
id (permission `runs.read_all`), so the graph can import a step whoever sent
it, and it can change nothing. A person's own key, from the Account page,
also works, but only for that person's runs.
Without it the API answers 401 with `{"error": ...}`; with a key, someone
else's run answers 404. The responses themselves did not change.
`GET /api/catalogue` and `/api/analyses/<id>` need no key.

## The graph's pages on the platform

The platform's web interface calls the graph's API from its server
(`web/graph/`, setting `KG_API_URL`): `GET /api/structures`, `/structures/{id}`,
`/content`, `/lineage`, `/export`, `/provenance`, `/compare`, `/tests`,
`/tests/{id}`, `/schemes/{id}`, `/schemes/{id}/counterparts`, `/response-datasets`
and `POST /api/imports/platform-step` (with `relation` for a knowledge space
when the graph has several equal relations). These are the graph's contract
towards the platform; `tests/test_web_graph.py` records the answers it relies on.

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
