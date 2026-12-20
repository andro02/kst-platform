# KST Platform

A platform that brings R and Python packages for knowledge space theory
(`kst`, `pks`, `DAKS` in R, `learning_spaces` in Python) into one environment: users
store response data, run analyses and review results without programming
in each package separately.

## Layout

| Folder | Contents |
|---|---|
| `core/ksplatform/` | Framework-independent core |
| `core/ksplatform/analyses/` | One module per analysis, discovered automatically; parameter descriptions |
| `core/ksplatform/runners/` | How analyses are executed: `Rscript`, in-process Python |
| `core/ksplatform/pipelines.py` | Pipelines of several steps: check, next options, run |
| `r/` | One R script per analysis, JSON in and out; shared helpers in `common.R` |
| `tests/` | pytest suite |
| `examples/data/` | Example datasets: a simulated chain, PISA 2003 (`DAKS::pisa`) |
| `examples/pipelines/` | Example pipelines |
| `examples/graph-exports/` | Structures exported from the knowledge graph, with their provenance |
| `web/` | Django: database and HTTP API (`runs/`), pages for people (`ui/`), the knowledge graph's pages (`graph/`), literature tracking (`literature/`) |
| `mcp-server/` | MCP server: every analysis as a tool for AI assistants |
| `docs/` | Design decisions and how-to guides |
| `journal/` | Weekly work journal (in Serbian) |

Planned: a usability evaluation.

This repository is the SOTIS course project. The research group's knowledge
graph project uses it through a JSON contract; see
[docs/graph-integration.md](docs/graph-integration.md).

## Available analyses

Analyses are grouped by the question they answer (`category`), so several
packages can offer the same kind of analysis.

| Category | Id | Package | Inputs | Output |
|---|---|---|---|---|
| derive_structure | `daks.iita` | DAKS | responses | prerequisite relation |
| derive_structure | `learning_spaces.iita` | learning_spaces (Python) | responses | prerequisite relation (same as `daks.iita`) |
| derive_structure | `pks.ita` | pks | responses | prerequisite relation (item tree analysis: a different method from IITA) |
| build_structure | `kst.space` | kst | prerequisite relation | knowledge structure |
| build_structure | `daks.space` | DAKS | prerequisite relation | knowledge structure (same as `kst.space`) |
| build_structure | `learning_spaces.space` | learning_spaces (Python) | prerequisite relation | knowledge structure (same as `kst.space`) |
| build_structure | `kst.relation` | kst | knowledge structure | prerequisite relation of the structure |
| build_structure | `daks.relation` | DAKS | knowledge structure | prerequisite relation of the structure (same as `kst.relation`) |
| data_fit | `kst.validate` | kst | knowledge structure, responses | gamma, VC, DI, DA |
| data_fit | `pks.blim` | pks | knowledge structure, responses | BLIM parameters and fit |
| assessment | `kst.assess` | kst | knowledge structure, responses | state of every respondent, outer and inner fringe |
| assessment | `pks.assess` | pks | knowledge structure, responses | most probable state of every respondent with its probability, fringes |

The full list by step, with descriptions of inputs, output and every
parameter:

```bash
python -m ksplatform catalogue          # readable text
python -m ksplatform catalogue --json   # for an interface or an MCP server
```

The same descriptions make every analysis a tool for AI assistants: see
[mcp-server/README.md](mcp-server/README.md) and the tools in
[mcp-server/tools.json](mcp-server/tools.json).

Adding one: [docs/adding-an-analysis.md](docs/adding-an-analysis.md).

How the packages, written independently and with different conventions, are
combined into one platform, how that is checked, and what we learned:
[docs/package-integration.md](docs/package-integration.md).

## Running

With Docker (R, packages and Python included):

```bash
docker compose run --rm app
```

Any command runs the same way inside the container, e.g.:

```bash
docker compose run --rm app python -m ksplatform catalogue
```

Locally, with R and the packages `jsonlite`, `kst`, `pks` (0.7-0 or newer)
and `DAKS` installed:

```bash
pip install -e ".[dev,python]"
pytest
```

## Example

```python
from ksplatform import KnowledgeStructure, PrerequisiteRelation, ResponseDataset, run_analysis

dataset = ResponseDataset.from_csv_file("examples/data/chain_example.csv")
iita = run_analysis("daks.iita", {"responses": dataset}, {"version": 2})
iita.result["pairs"]        # [["a", "b"], ["a", "c"], ["b", "c"]]
iita.environment            # R and package versions
iita.input_hashes           # which exact data it ran on

relation = PrerequisiteRelation.from_payload(iita.result)
space = run_analysis("kst.space", {"relation": relation})
space.result["states"]      # one 0/1 row per knowledge state

structure = KnowledgeStructure.from_payload(space.result)
fit = run_analysis("kst.validate", {"structure": structure, "responses": dataset})
fit.result["gamma"], fit.result["di"]
```

## Pipelines

The user chooses every step before anything runs: which analysis (package
and function) and with which parameters, and where each input comes from
(a data input or the output of an earlier step). The whole pipeline is
checked first; `next_options` lists only the analyses that can be added at
a given point, so an interface never offers a combination that cannot run.

```bash
python -m ksplatform check examples/pipelines/derive-check-assess.json --data responses=examples/data/chain_example.csv
python -m ksplatform run   examples/pipelines/derive-check-assess.json --data responses=examples/data/chain_example.csv --out run.json
```

```python
from ksplatform.pipelines import next_options, run_pipeline, validate
```

Every step's run carries the hash of its inputs, so the output of one step
is recorded as the input of the next.

## Structures from the knowledge graph

Relations and spaces exported from the group's knowledge graph are read
directly as data inputs, so a pipeline can start from them:

```bash
python -m ksplatform run examples/pipelines/from-graph.json \
    --data relation=examples/graph-exports/pr-pisa-iita-v2.json \
    --data responses=examples/data/pisa.csv
```

`examples/graph-exports/` holds real exports made with the graph's own tool.
Tests check that the platform reads them with the hash the graph computed and
that each one goes into kst, DAKS and learning_spaces and comes back unchanged.

## The knowledge graph in the web interface

With the graph's API running (`python -m api` in knowledge-graph-storage) and
`KG_API_URL` set to its address, the menu gets **Knowledge graph**:

- every structure in the graph (relations, knowledge spaces, Q-matrices,
  learning progressions, competency mappings), filtered by kind and test;
- one structure: what it says (Hasse diagram, Q-matrix table or links), where
  it came from (method, parameters, software and people, inputs, hash) and
  what it was made from;
- **compare** it with others of the same kind over the same test: precision,
  recall, F1 and the links that differ;
- **use in a pipeline**: a relation or knowledge space is copied, byte for
  byte, to the user's data and the builder opens with it;
- on **Data**, *In the graph?* finds by hash what the graph already knows about
  an uploaded response file;
- on a run's page, **send to the knowledge graph** a step of `daks.iita`,
  `pks.ita` or `kst.space`. The graph then reads the run from the platform's
  API; the platform remembers the id it got there and offers it as the relation
  a knowledge space was built from.

The platform's server makes every call to the graph (`web/graph/client.py`),
so browsers need no access to it. For the graph to read runs that users send
it, give it a service key (an account that may read any run by id, and change
nothing):

```bash
docker compose run --rm web python web/manage.py service_key   # prints the key
```

The graph sends it as `Authorization: Token <key>`. Without `KG_API_URL` the
graph pages only say how to connect it; the rest of the platform does not
depend on the graph.

```bash
KG_API_URL=http://host.docker.internal:8001 docker compose up web     # graph API on this computer
```

## Literature

**Literature** shows the newest publications on knowledge space theory and
related methods, fetched from [OpenAlex](https://openalex.org) (journals,
conferences, books) and [arXiv](https://arxiv.org) (preprints) for the topics
followed: knowledge space theory, competence-based KST, item tree analysis,
cognitive diagnosis models and Q-matrices from the start; anyone signed in can
follow more. A paper found in both sources, or under several topics, is kept
once (by DOI or title). The page marks what is new since the person's last
visit and filters by topic, source and words.

Fetching runs by itself every 12 hours in the `literature` service, and on
demand from the page:

```bash
docker compose up web literature                              # the site, and fetching every 12 hours
docker compose run --rm web python web/manage.py fetch_literature   # once
```

Each source is one class in `web/literature/sources.py`; another source is one
more class. An OpenAlex key (free, `OPENALEX_API_KEY`) raises its daily
allowance but is not needed. `GET /api/literature` gives the same list as
JSON, and the MCP server offers it as `latest_publications`.

## Web interface

`docker compose up web`, then open http://localhost:8000/, create an account
and sign in. Everyone sees only their own data, runs and saved pipelines.

- **Data**: upload responses (`.csv`) or a structure (`.json`, e.g. from the
  knowledge graph), and see what is stored.
- **Build a pipeline**: choose the data, then add steps one by one. For each
  step the page offers only the analyses that can use what came before,
  grouped by the question they answer, with the package, a description and a
  form for every parameter. Colours mark the kind of data each step takes and
  gives. Check the pipeline, then run it.
- **Runs**: every run with its results: relations and knowledge spaces as
  Hasse diagrams, fit measures with how to read them, BLIM error rates, and
  every student's state with what they are ready to learn. Each step shows
  where its inputs came from and can be downloaded in the form the knowledge
  graph reads. A run's steps can be saved as a pipeline from its page.
- **Saved pipelines**: pipelines kept under a name. Opening one puts its
  steps in the builder with the latest data of the right kind, which can be
  changed before running, so the same analysis runs on new data in two clicks.
  The builder saves too; saving under the same name replaces the old version.
- **Account**: the key for services (see below).

The builder uses the HTTP API below, so the page offers exactly what the API
allows.

## Database and HTTP API

`web/` is a Django project around the core: it stores the data users bring
(responses, relations, structures, byte for byte, with their hash) and every
pipeline run with each step's result and provenance, in PostgreSQL. The
whole API is JSON:

| Endpoint | What |
|---|---|
| `GET /api/catalogue` | analyses grouped by step, with descriptions |
| `GET /api/analyses/<id>` | one analysis: inputs, output, parameters |
| `GET/POST /api/datasets` | list / upload (form field `file`: a `.csv` of responses or a `.json` structure) |
| `GET /api/datasets/<id>` and `/content` | one dataset, and the file as uploaded |
| `POST /api/pipelines/options` | `{"steps", "data"}`: the steps that can come next |
| `POST /api/pipelines/check` | `{"spec", "data"}`: every problem, without running |
| `GET/POST /api/pipelines/saved` | list / save `{"name", "spec"}` (the same name replaces) |
| `GET/DELETE /api/pipelines/saved/<id>` | one saved pipeline with its steps / delete it |
| `GET/POST /api/runs` | list / check, run and store a pipeline |
| `GET /api/runs/<id>` | a run with every step's result and provenance |
| `GET /api/runs/<id>/steps/<step>` | one step as `AnalysisRun.to_dict()`, the form the knowledge graph reads |

`data` maps a pipeline's data inputs to dataset ids, e.g. `{"responses": "<id>"}`.

**Who is asking.** The catalogue and analysis descriptions are open. Every
other endpoint answers for one person and sees only their datasets, runs and
saved pipelines (someone else's id answers 404; no one signed in, 401):

- a browser signed in to the platform; requests that change data must also
  send the CSRF token in the `X-CSRFToken` header, as the builder does;
- a service (the knowledge graph's import, the MCP server) with a key, made
  on the Account page and sent as `Authorization: Token <key>`. The service
  acts as that person. A new key stops the old one from working.

```bash
docker compose up web     # API at http://localhost:8000/api/, admin at /admin/
KEY=...                   # from http://localhost:8000/account
curl -H "Authorization: Token $KEY" -F file=@examples/data/pisa.csv http://localhost:8000/api/datasets
```

Stored data can also be browsed in Django's admin
(`docker compose run --rm web python web/manage.py createsuperuser` first).
Data and runs stored before accounts existed have no owner and are visible
only there.

## Conventions

- A pair `(a, b)` means *a is a prerequisite of b*: whoever masters b also masters a.
- Structures always carry the full list of items, so isolated items are not lost.
- Code, names and comments are in English.
