# KST Platform

A web platform for analysing test and questionnaire data with **knowledge space
theory** (KST) and related methods. It brings the R packages `kst`, `pks`,
`DAKS` and `CDM` and the Python package `learning_spaces` into one environment: users
store response data, choose and run analyses from any of the packages, and
review the results, without programming in each package separately.

What it does:

- **Analyses from five packages, chosen step by step.** Find which items are
  prerequisites of which (IITA, ITA), build the knowledge space, check how well
  it fits the data, and assess each student's knowledge state, what they are
  ready to learn next, and which competencies they have mastered (DINA). For each step the user picks the package and function,
  with a description of every option.
- **Data, runs and results in a database**, per user, with the provenance of
  every result (package versions, parameters, hashes of the inputs).
- **Literature tracking**: the newest publications on KST and related methods,
  fetched regularly from OpenAlex and arXiv.
- **A connection to the research group's knowledge graph**: browse, compare and
  use its structures, and send results to it.
- **An MCP server**, so AI assistants can use every analysis as a tool.

This repository is the SOTIS course project (Projekat 7). The research group's
knowledge graph project uses it as a service; see
[docs/graph-integration.md](docs/graph-integration.md).

## Quick start

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/)
(on Windows with WSL 2) and Git. R, the packages, Python and PostgreSQL all
run inside Docker.

```bash
git clone https://github.com/andro02/kst-platform.git
cd kst-platform
docker compose up web literature
```

The first start builds the images, one for the platform and one for every package
(R or Python), and takes several minutes; later starts take seconds. When the log shows
`Starting development server at http://0.0.0.0:8000/`, open
**http://localhost:8000/** and create an account.

`Ctrl+C` stops the site; `docker compose stop` then stops the database too (nothing is deleted). `web` is the site; `literature` fetches new
publications now and every 12 hours, and can be left out.

## First steps

A five-minute tour with the example data in `examples/data/` (PISA 2003: 340
students, 5 items a–e, 1 = solved):

1. **Data** → upload `examples/data/pisa.csv`.
2. **Build a pipeline** → choose the PISA data, then add steps. Each time the
   page offers only what can follow, grouped by question, with the package and
   a description:
   - *Derive a structure from response data*: `iita` from DAKS, the
     prerequisite relation;
   - *Build or transform a structure*: `kspace` from kst, the knowledge space;
   - *Check how well a structure fits response data*: `kvalidate` from kst;
   - *Assess respondents*: `predict.blim` from pks, each student's state.

   **Run pipeline**.
3. The run's page shows the relation and the space as Hasse diagrams (items
   a, b and c are prerequisites of e; 7 knowledge states), the fit (gamma about
   0.84, with how to read it) and every student's state with what they should
   learn next. At the bottom, **Save pipeline** keeps its steps under a name.
4. **Saved pipelines** → open it and run it on `examples/data/chain_example.csv`.
5. **Literature** → the newest publications on the followed topics.

## Configuration

Settings come from environment variables; Docker Compose passes these on:

| Variable | What it does | Default |
|---|---|---|
| `KG_API_URL` | the knowledge graph's API; adds the **Knowledge graph** pages | off |
| `OPENALEX_API_KEY` | a free OpenAlex key, for a larger daily allowance | none needed |
| `DATABASE_URL` | PostgreSQL in Docker; SQLite when not set (local runs, tests) | set by Compose |
| `DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS` | Django's, for running outside development | development values |

In PowerShell a variable is set for the next command like this:

```powershell
$env:KG_API_URL = "http://host.docker.internal:8001"; docker compose up web literature
```

## Docker services

| Command | What |
|---|---|
| `docker compose up web literature` | the site at http://localhost:8000/ and literature fetching |
| `docker compose logs worker` | what the worker did; it runs the pipelines and starts together with `web` |
| `docker compose run --rm app` | the test suite (about 360 tests, a minute or two) |
| `docker compose run --rm web python web/manage.py fetch_literature` | fetch publications once |
| `docker compose run --rm web python web/manage.py service_key` | a key for the knowledge graph (below) |
| `docker compose run --rm web python web/manage.py createsuperuser` | an account for the admin at `/admin/` |
| `docker compose build` | rebuild the images after `pyproject.toml`, a `Dockerfile` or something in `tools/` changed |
| `docker compose down -v` | stop and **delete the database** (all accounts, data and runs) |

## Troubleshooting

- **Docker does not start on Windows** (WSL errors such as `0x800705aa`): run
  `wsl --shutdown`, restart Docker Desktop, and check that virtualisation is
  on in the BIOS.
- **Port 8000 is in use**: stop the other program, or change the
  left-hand port under `ports:` in `docker-compose.yml`.
- **A new feature's page gives an error after `git pull`**: run
  `docker compose build`, then start again (migrations run on every start).
- **A pipeline runs for minutes**: some functions slow down sharply with the number of
  items. The step fails with the reason after 10 minutes at the latest. For more than
  12 items use `learning_spaces.iita` or `pks.ita` instead of `daks.iita`.
- **A run stays "Queued"**: the worker is not running. `docker compose ps worker`,
  then `docker compose up -d worker`.
- **Literature: "did not answer"**: the source was unreachable or busy; the
  next fetch tries again, and the other source still works.
- **No "Knowledge graph" in the menu**: `KG_API_URL` is not set, see above.

## The web interface

- **Data**: upload responses (`.csv` with commas, semicolons or tabs, or `.xlsx`:
  a header row of item ids, one row of 0/1 per respondent) or a structure
  (`.json`, e.g. from the knowledge graph). A stored file can be opened, looked
  through and downloaded. The first column may name the students (a heading
  such as `code`, `id`, `ime` or `šifra`, or a different value in every row):
  results are then shown by those labels, only to the owner. The labels are
  stored apart from the responses and are never part of the API, the knowledge
  graph or MCP. Prefer codes to names, and delete the labels when they are no
  longer needed.
- **Build a pipeline**: choose the data, then add steps one by one. For each
  step the page offers only the analyses that can use what came before,
  grouped by the question they answer, with the package, a description and a
  form for every parameter. Colours mark the kind of data each step takes and
  gives. Check the pipeline, then run it.
- **Runs**: every run with its results: relations and knowledge spaces as
  Hasse diagrams, fit measures with how to read them, BLIM error rates, and
  every student's state with what they are ready to learn. Each step shows
  where its inputs came from and can be downloaded in the form the knowledge
  graph reads.
  A run goes on without the page: its state (queued, running, succeeded, failed) and
  finished steps appear as they come. A dot next to **Runs** in the menu means that
  something is running, a number that so many runs finished since you last looked.
- **Saved pipelines**: pipelines kept under a name. Opening one puts its
  steps in the builder with the latest data of the right kind, which can be
  changed before running. Saving under the same name replaces the old version.
- **Literature**: see [Literature](#literature).
- **Knowledge graph** (when connected): see [The knowledge graph](#the-knowledge-graph).
- **Account** (your name, top right): the key for services such as the MCP server.

Everyone sees only their own data, runs and saved pipelines.

## Available analyses

Analyses are grouped by the question they answer, so several packages can
offer the same kind of analysis and the user chooses between them.

| Question | Id | Package | Inputs | Output |
|---|---|---|---|---|
| Derive a structure | `daks.iita` | DAKS | responses | prerequisite relation (inductive item tree analysis) |
| Derive a structure | `learning_spaces.iita` | learning_spaces (Python) | responses | prerequisite relation (same as `daks.iita`) |
| Derive a structure | `pks.ita` | pks | responses | prerequisite relation (item tree analysis: a different method from IITA) |
| Build a structure | `kst.space` | kst | prerequisite relation | knowledge structure |
| Build a structure | `daks.space` | DAKS | prerequisite relation | knowledge structure (same as `kst.space`) |
| Build a structure | `learning_spaces.space` | learning_spaces (Python) | prerequisite relation | knowledge structure (same as `kst.space`) |
| Build a structure | `kst.relation` | kst | knowledge structure | prerequisite relation of the structure |
| Build a structure | `daks.relation` | DAKS | knowledge structure | prerequisite relation of the structure (same as `kst.relation`) |
| Check fit | `kst.validate` | kst | knowledge structure, responses | gamma, VC, DI, DA |
| Check fit | `pks.blim` | pks | knowledge structure, responses | BLIM parameters and fit |
| Assess respondents | `kst.assess` | kst | knowledge structure, responses | state of every respondent, outer and inner fringe |
| Assess respondents | `pks.assess` | pks | knowledge structure, responses | most probable state of every respondent with its probability, fringes |
| Assess respondents | `cdm.din` | CDM | Q-matrix, responses | which competencies every respondent mastered, with probabilities (DINA or DINO model); guessing and slipping per item |

How these independently written packages are combined, how that is checked,
and what we learned: [docs/package-integration.md](docs/package-integration.md).
Every package is in a container of its own. **Adding a package**, step by step:
[tools/README.md](tools/README.md).

`cdm.din` needs responses and a **Q-matrix**: a CSV or Excel table with the
heading `item`, then the competencies, and a row per item with 1 for every
competency it requires. Upload it on **Data**, or take one from the knowledge
graph. To try it, use `examples/data/fraction_subtraction.csv` and
`fraction_subtraction_q.csv` ([about the data](examples/data/README.md)).

## Literature

**Literature** shows the newest publications on knowledge space theory and
related methods, fetched from [OpenAlex](https://openalex.org) (journals,
conferences, books) and [arXiv](https://arxiv.org) (preprints) for the topics
followed: knowledge space theory, competence-based KST, item tree analysis,
cognitive diagnosis models and Q-matrices from the start; anyone signed in can
follow more. A paper found in both sources, or under several topics, is kept
once (by DOI or title). The page marks what is new since the person's last
visit and filters by topic, source and words.

Fetching runs every 12 hours in the `literature` service, and on demand from
the page. Each source is one class in `web/literature/sources.py`; another
source is one more class. `GET /api/literature` gives the same list as JSON,
and the MCP server offers it as `latest_publications`.

## The knowledge graph

The graph keeps structures from every source the group uses (data, experts,
language models, QUERY, Learning Commons) with where each came from. The
platform computes; the graph keeps and compares.

To use both on one computer, make the graph's key once, here:

```powershell
docker compose run --rm web python web/manage.py service_key
```

and write it in the group's knowledge-graph-storage repository, in
`infra/.env`, as `KG_PLATFORM_TOKEN=<the key>`. Then start the graph's API
there (it needs Python 3.11 or newer):

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r api/requirements.txt
.venv\Scripts\python -m api --files --platform http://localhost:8000
```

and the platform here, in another terminal:

```powershell
$env:KG_API_URL = "http://host.docker.internal:8001"
docker compose up web literature
```

The menu now has **Knowledge graph**:

- every structure in the graph (relations, knowledge spaces, Q-matrices,
  learning progressions, competency mappings), filtered by kind and test;
- one structure: what it says (Hasse diagram, Q-matrix table or links), where
  it came from (method, parameters, software and people, inputs, hash) and
  what it was made from;
- **compare** it with others of the same kind over the same test: relations and
  knowledge spaces by precision, recall and the links or states that differ,
  Q-matrices by the share of equal cells, Cohen's kappa and the cells that
  differ, with the texts of the items and competencies;
- **competencies and standards**: each competency with the Learning Commons
  standard it matches, and the standards that come before and after it;
- **download** the structure for the R and Python packages (a Q-matrix as CSV,
  a relation or knowledge space as JSON) and its provenance (Turtle);
- **use in a pipeline**: a relation, knowledge space or Q-matrix over test
  items is copied to the user's data and the builder opens with it (a Q-matrix
  only when it has no unknown cells).
  Relations between competencies, progressions and mappings can be
  viewed but not analysed yet. Checking fit and assessing students also needs
  the responses to the same test, which the graph does not hold;
- on **Data**, *In the graph?* finds by hash what the graph already knows about
  an uploaded response file;
- on a run's page, under a step's result, **send to the knowledge graph** a step of `daks.iita`,
  `pks.ita` or `kst.space`. The graph then reads the run from the platform's
  API; the platform remembers the id it got there and offers it as the relation
  a knowledge space was built from.

The platform's server makes every call to the graph (`web/graph/client.py`),
so browsers need no access to it. The service key belongs to an account that
may read any run by its id, so the graph can read the runs users send it, but
cannot change other people's data. The graph sends it as
`Authorization: Token <key>`; making a new key stops the old one. Without `KG_API_URL` the rest of the platform
works the same.

Structures exported from the graph can also be used without it:
`examples/graph-exports/` holds real exports, and tests check that the
platform reads them with the hash the graph computed and that each one goes
into kst, DAKS and learning_spaces and comes back unchanged.

## MCP server for AI assistants

`mcp-server/` lets an assistant that speaks the Model Context Protocol use the
platform: upload data, run any analysis (each is a tool, described from the
catalogue) or a whole pipeline, read results, and see the newest literature.
It works through the HTTP API with a person's key from the Account page, so
everything it runs is in that person's account. Setup and the list of tools:
[mcp-server/README.md](mcp-server/README.md); every tool's description:
[mcp-server/tools.json](mcp-server/tools.json).

## HTTP API

The web interface, the knowledge graph and the MCP server all use the same
JSON API:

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
| `GET/POST /api/runs` | list / check, run and store a pipeline; with `"background": true` it is queued, see `status` in `GET /api/runs/<id>` |
| `GET /api/runs/<id>` | a run with every step's result and provenance |
| `GET /api/runs/<id>/steps/<step>` | one step as `AnalysisRun.to_dict()`, the form the knowledge graph reads |
| `GET /api/literature` | the newest publications (`topic`, `q`, `days`, `limit`) |

`data` maps a pipeline's data inputs to dataset ids, e.g. `{"responses": "<id>"}`.

**Who is asking.** The catalogue and analysis descriptions are open. Every
other endpoint answers for one person and sees only their datasets, runs and
saved pipelines (someone else's id answers 404; no one signed in, 401):

- a browser signed in to the platform; requests that change data must also
  send the CSRF token in the `X-CSRFToken` header, as the builder does;
- a service with a key, made on the Account page and sent as
  `Authorization: Token <key>`. The service acts as that person. A new key
  stops the old one from working.

```bash
KEY=...    # from http://localhost:8000/account
curl -H "Authorization: Token $KEY" -F file=@examples/data/pisa.csv http://localhost:8000/api/datasets
```

## The core without the web

`core/ksplatform` is independent of Django and can be used from Python or the
command line, inside Docker or locally. Locally the packages run on this computer:
install R with `jsonlite`, `kst`, `DAKS`, `pks` 0.7-0 or newer and `CDM`, then
`pip install -e ".[dev]" -r tools/learning_spaces/requirements.txt`. Analyses whose package
is missing are listed but cannot run.

```bash
docker compose run --rm app python -m ksplatform catalogue          # every analysis, readable
docker compose run --rm app python -m ksplatform catalogue --json   # the same, for programs
docker compose run --rm app python -m ksplatform run examples/pipelines/derive-check-assess.json \
    --data responses=examples/data/chain_example.csv --out run.json
```

```python
from ksplatform import KnowledgeStructure, PrerequisiteRelation, ResponseDataset, run_analysis

dataset = ResponseDataset.from_csv_file("examples/data/chain_example.csv")
iita = run_analysis("daks.iita", {"responses": dataset}, {"version": 2})
iita.result["pairs"]        # [["a", "b"], ["a", "c"], ["b", "c"]]
iita.environment            # R and package versions
iita.input_hashes           # which exact data it ran on

relation = PrerequisiteRelation.from_payload(iita.result)
space = run_analysis("kst.space", {"relation": relation})

structure = KnowledgeStructure.from_payload(space.result)
fit = run_analysis("kst.validate", {"structure": structure, "responses": dataset})
fit.result["gamma"], fit.result["di"]
```

**Pipelines.** The user chooses every step before anything runs: which
analysis (package and function), with which parameters, and where each input
comes from (a data input or an earlier step's output). The whole pipeline is
checked first, and `next_options` lists only the analyses that can be added at
a given point (`ksplatform.pipelines`: `next_options`, `validate`,
`run_pipeline`). Every step records the hash of its inputs, so the output of
one step is recorded as the input of the next.

## Repository layout

| Folder | Contents |
|---|---|
| `core/ksplatform/` | the core: data kinds, the catalogue of analyses, running them in the tools, pipelines |
| `tools/` | the packages, one folder and container each: a description, a script per analysis, a Dockerfile; templates for new ones |
| `web/` | Django: database and HTTP API (`runs/`), pages (`ui/`), knowledge graph pages (`graph/`), literature (`literature/`) |
| `mcp-server/` | MCP server: every analysis as a tool for AI assistants |
| `examples/` | example data, pipelines and structures exported from the knowledge graph |
| `tests/` | pytest suite |
| `docs/` | design decisions and guides |
| `journal/` | weekly work journal (in Serbian) |

## Documentation

| Document | About |
|---|---|
| [docs/package-integration.md](docs/package-integration.md) | how the packages differ, how they are combined, how it is checked, what we learned |
| [docs/decisions.md](docs/decisions.md) | every design decision, with its date and reasons |
| [tools/README.md](tools/README.md) | adding a package or an analysis |
| [docs/graph-integration.md](docs/graph-integration.md) | the contract with the knowledge graph |
| [mcp-server/README.md](mcp-server/README.md) | the MCP server |
| [journal/](journal/) | what was done each week |

## Conventions

- A pair `(a, b)` means *a is a prerequisite of b*: whoever masters b also masters a.
- Structures always carry the full list of items, so isolated items are not lost.
- Code, names and comments are in English; the journal is in Serbian.
