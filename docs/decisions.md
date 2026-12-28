# Design decisions

Short records of decisions and why they were made. Newest first.

## 2026-12-28: Pipelines run in a worker, and no page waits for them

- **Why.** Some analyses take minutes. The page was blocked until the end, and
  closing it lost sight of the run. This replaces "Runs are synchronous" (the
  first web version).
- **The database is the queue.** A run is stored as queued; the service `worker`
  (`manage.py run_worker`) claims it, up to three at a time, and stores every step
  as it finishes. Celery or Redis would add two more services for a few runs a day.
- **Nothing is lost on a restart.** A run that was interrupted starts again from
  its first step. This assumes one worker service.
- **The API still waits unless asked not to** (`"background": true`), so MCP and
  the graph project need no change. Without a worker (`KST_WORKER` not set, local
  development and tests) every run is done in the request, as before.
- **The browser asks every two seconds, and only while something runs.** Pushing
  from the server would need another kind of web server.
- **"New" ends when the owner opens the run or the list of runs**, as with
  literature.
- **A run cannot be stopped.** A step ends after 10 minutes at the latest.

## 2026-12-28: Every package is a tool

- **kst, DAKS, pks and learning_spaces moved out of the platform's image**, each to
  a folder in `tools/` with its own container, as CDM. This replaces "the four KST packages
  stay in the image" in the entry below. The platform's image has no R any more.
- **There is one way to add an analysis.** Python modules in
  `ksplatform/analyses/`, `RScriptRunner` and `PythonRunner` are gone; a
  description is always a `tool.json`. Two ways would mean two guides and two
  places to look.
- **Ids, descriptions, parameters and results are unchanged**, checked by
  comparing the catalogue and 52 runs (every analysis, every choice of a
  parameter, two data files) before and after. The knowledge graph and saved
  pipelines notice nothing.
- **Without Docker the same folders run on this computer** (`KST_TOOLS` not set),
  by the same `serve.py` without a server. Tests, local development and the
  graph project's contract test need no containers.
- **Parameters that packages share are written in each `tool.json`**, because a
  tool must not depend on another. A test keeps them equal.
- **When two tools offer the same id, the one listed first keeps it.**

## 2026-12-27: Analyses can live in containers of their own (tools)

- **Why.** Adding a package meant changing this repository and rebuilding its
  image. Now its author makes a container, and the platform needs its address.
- **One container per package, not per analysis**: the functions of a package
  share its versions, and there are fewer containers to run.
- **Two requests over HTTP**, `GET /describe` and `POST /run`. The alternative,
  starting containers from the platform, needs access to Docker itself, which
  would let the site control the whole computer.
- **A tool is a `tool.json` and scripts**; `tools/serve.py` does the rest with
  the standard library only. The scripts have the same contract as `r/*.R`, so
  moving an analysis between the platform and a tool does not change it.
- **The platform's own analyses win a clash of ids**, and a tool that is wrong
  or silent is left out with the reason. Descriptions are kept for a minute; a
  silent tool is asked again after 5 seconds.
- **The four KST packages stay in the image for now.** They work together, and
  moving them is a separate change.
- **CDM is the first tool**: `din`, with the DINA and DINO rules. The package
  is small, maintained, and what the graph's Q-matrix export was checked with.
- **Mastery has three answers.** Yes from 80 %, no up to 20 %, otherwise
  unsure with the probability, because a value near 50 % usually means that the
  responses say nothing about the competency.
- **A Q-matrix is recognised by a first column headed `item`**, or chosen on the
  form. Unknown cells are refused: the model needs every one.

## 2026-12-27: Files as people have them, and labels of students kept apart

- **Reading is separate from the data itself** (`ksplatform/importing.py`).
  `ResponseDataset` stays strict; the importer turns semicolons, tabs, Excel
  files and other encodings into the plain CSV it reads. A file that is already
  plain is kept byte for byte, so its hash still matches the knowledge graph's.
  Otherwise the hash is that of the plain CSV, so the same responses saved by
  Excel or by R are recognised as the same.
- **Labels of students never enter the responses.** They are taken out while
  reading and stored in their own field, which only the owner's pages read. The
  API, the graph and MCP get the plain CSV, so there is nothing to filter and
  nothing to forget; a test looks for labels in every answer of the API.
- **A first column counts as labels only if its heading says so or every value
  differs.** Otherwise it is an item with a mistake, and the message names the
  line and column.
- **An empty cell is refused, not guessed.** Whether it means "not solved"
  depends on the test, so the person decides.
- **IITA's refusal is explained.** DAKS and learning_spaces say "each item must
  be solved at least once" also when every item was solved but one has no
  counterexamples (whoever solved it solved everything else), which a small
  class easily has. The adapters say which case it is.
- **Repeated steps are a warning, not an error**: the result is right, only
  computed twice. Steps are the same when analysis, parameters (with defaults)
  and inputs are, also through an earlier repeated step.
- **The site listens on this computer only** (`127.0.0.1`), and the database has no
  port outside Docker: only the platform uses it, and a PostgreSQL installed on
  Windows would be in its way.

## 2026-12-25: The graph's pages show words, and measures by kind

- **Each kind of structure has its own measures.** The graph compares
  Q-matrices by cells (accuracy, Cohen's kappa) and knowledge spaces by states;
  the page assumed the measures of relations and failed on the others. The
  measures are now a table by kind (`web/graph/reading.py`). A kind it does not
  know shows the numbers the graph gave, and a missing measure is a dash.
- **Texts instead of ids.** Items and competencies are shown with the text or
  label the graph has; the id stays next to it, because files use ids.
- **Only structures over a test can start a pipeline.** A relation between
  competencies has no test, so there are no responses to use it with, and the
  graph does not export it.
- **Unknown cells of a Q-matrix are written as NA** when it is downloaded, and
  the page says so; the graph refuses to guess them.
- **Fractions from Learning Commons are LaTeX**; the few commands it uses are
  turned into plain text, so no formula library is needed.

## 2026-12-20: Literature from OpenAlex and arXiv, fetched by a scheduled command

- **Two open sources that complement each other.** OpenAlex covers journals,
  conferences and books (with abstracts, DOIs and citation counts) and needs
  no key; arXiv covers preprints, where new methods often appear first. Both
  are free and documented. Google Scholar has no API; Semantic Scholar and
  Crossref can be added as further classes.
- **Topics are phrases searched in every source**, editable on the page, so
  users decide what is followed. The first fetch of a topic looks a year back;
  later ones look back from the last successful fetch with a week of overlap,
  because sources add papers with earlier dates.
- **Each paper is kept once**: by the source's id, then by DOI, then by a
  normalised title (at least 20 letters, so short titles are not merged). A
  paper found again fills in what the first source lacked (PDF, abstract).
- **Fetching is a management command** run every 12 hours by a Compose
  service, and from the page at most every 10 minutes. No task queue: a fetch
  takes under a minute (arXiv asks for 3 s between calls). A source that fails
  is recorded and shown, and the others go on.
- **The parsers are tested on answers in the documented formats**; the sources
  themselves are not called in tests.

## 2026-12-20: MCP server on the HTTP API, tools generated from the catalogue

- **The server works through the platform's API with a person's key**, not by
  importing the core. Runs and data are then stored in that person's account
  and visible on the web, the assistant's computer needs no R, and the API's
  checks (ownership, pipeline validation) apply to assistants as to people.
- **One tool per analysis, generated** from the same description as the
  catalogue and the web forms (`Analysis.describe()`, now with the parameters'
  JSON Schema). A new analysis becomes a tool without any change, and the tool
  says which package and function it is, what each input and parameter means
  and what it returns. Fixed tools cover data, pipelines and runs.
- **Tools are separate from the MCP library** (`tools.py`), so their
  descriptions are tested on their own; `server.py` only serves them. Written
  for version 2 of the MCP Python SDK, pinned to it.
- **`mcp-server/tools.json`** holds every tool as the server lists it, for
  reading without starting anything; a test fails when it is out of date.

## 2026-12-20: The knowledge graph in the web interface, through the platform's server

- **The server calls the graph, not the browser.** One place knows the graph's
  address (`KG_API_URL`), the graph needs no CORS settings and need not be
  reachable from users' computers, and its errors are turned into messages on
  the page. Only the standard library is used for the calls.
- **A separate Django app (`web/graph/`).** The rest of the platform does not
  import it; the platform runs the same without the graph, and the graph's
  pages can change without touching runs, data or the builder. Two small hooks
  link them: the menu entry and the form on a run's page.
- **A structure becomes data unchanged.** "Use in a pipeline" stores the
  graph's export byte for byte, so its hash is the one the graph records, and
  the same structure is not stored twice.
- **Sending a step: the graph fetches it.** The platform only tells the graph
  which run and step; the graph reads them from the platform's API and checks
  them itself, as its import was designed. To read a run that any user sent,
  it uses a service account whose key may read every run by id
  (`runs.read_all`) and nothing else.
- **The platform remembers what it sent** (step → id in the graph): the run's
  page shows where a step went, and a knowledge space is sent with the
  relation it was built from, which the graph needs when it holds several
  equal relations. Found by trying the real graph API, not in the mocks.

## 2026-12-20: Accounts, keys for services, saved pipelines

- **Everything belongs to someone.** Datasets, runs and saved pipelines have
  an owner, and every query is made through the owner, so someone else's id
  is answered exactly like an id that does not exist (404). A pipeline cannot
  use someone else's dataset either.
- **Django's own accounts**, with its sign-in, sign-out and password
  checks: nothing written by hand where security is concerned.
- **Two ways to ask the API.** A browser uses its session; because a session
  is sent by the browser on its own, changes also need the CSRF token. A
  service (the knowledge graph's import, the MCP server) sends a key,
  `Authorization: Token <key>`, which nothing sends on its own, so no CSRF
  token is needed. One key per person, shown once; a new key replaces the old
  one. A library for this (Django REST framework) was not added, because the
  API is a dozen small views and this is about thirty lines.
- **The catalogue stays open**: what the platform can do is no secret, and
  the graph and the MCP server can describe the analyses without a key.
- **A saved pipeline keeps steps, not data.** It is checked when saved (every
  analysis, parameter and link between steps) and run on whatever data is
  chosen later; the data are checked then, as for any pipeline. Names are
  unique per person, and saving under a name replaces it.
- Rows from before accounts have no owner; they stay in the database and are
  visible only in the admin.

## 2026-12-16: Web interface on the API, with server-drawn diagrams

- **The builder is a small script on the HTTP API** (`ui/static/ui/builder.js`,
  no framework). It asks `/api/pipelines/options` what can come next after
  every change, so the page offers only steps that can run and cannot drift
  from what the API accepts. The result pages are rendered on the server from
  the database.
- **One colour per kind of data** (responses, relation, structure, results),
  shown wherever data appears, so a user sees why a step can follow another:
  its input has the colour of an earlier output.
- **Results in the field's own pictures.** Relations and knowledge spaces are
  drawn as Hasse diagrams (only direct links; equivalent items as one node;
  spaces with more than 64 states are listed instead), as SVG generated on
  the server, with no JavaScript library.
- **Open for new result kinds.** Each output kind has its template
  (`ui/templates/ui/results/<kind>.html`); a kind without one is shown as
  JSON. A new analysis with a new output kind needs only a new template.
- **Written for people, in plain words:** measures say how to read them
  ("lower is better"), errors say what is wrong with which file, empty pages
  say what to do next. The font is Atkinson Hyperlegible, made for
  legibility, since the interface is the subject of a usability evaluation.
- **Tested in a real browser:** a Playwright test builds and runs a pipeline
  by clicking (skipped where no browser is installed, e.g. in Docker).

## 2026-12-15: Database and HTTP API in Django, around an unchanged core

`web/` is a Django project; the core does not import it and did not change.

- **What is stored.** Datasets byte for byte as uploaded (the hash of
  responses is the hash of the file, the same one the knowledge graph records
  for the same file), with their kind, items and content hash. Pipeline runs
  with the spec, which dataset fed which data input, the status, and every
  finished step field for field as the core's `AnalysisRun`, so a stored step
  is served exactly as `to_dict()` gives it and the graph can read it.
- **Plain JSON views, no REST framework.** The API is a dozen endpoints over
  the core's functions (`catalogue`, `next_options`, `validate`,
  `run_pipeline`); a framework would add a layer and a dependency without
  removing code.
- **Runs are synchronous.** The analyses take seconds; a run is checked,
  executed and stored in one request. An invalid pipeline stores nothing; a
  step that fails while running is stored as a failed run with the steps
  before it. A task queue can come later if runs get long.
- **Configured from the environment.** `DATABASE_URL` selects PostgreSQL (in
  Docker); without it SQLite is used, so tests run anywhere. The API tests
  pass on both.
- **CSRF is off for the API.** It uses no cookies or sessions; when users and
  logins come, the API gets token authentication instead.

## 2026-12-15: Exports from the graph go into the packages unchanged (T11)

The graph project has to show that a structure exported from the graph is
loaded unchanged into R and Python packages. Checked on real exports made
with the graph's tool (`examples/graph-exports/`), in two ways:

- **Same hash.** The platform reads each export with exactly the content hash
  the graph computed (`export.py --hash`).
- **Round trip through the packages.** Each exported relation goes into a
  knowledge space in kst, DAKS and learning_spaces, and back into a relation
  with kst and DAKS: all 12 combinations give the original relation. The
  exported space goes into a relation and back into the same space.

For the way back, two analyses derive the prerequisite relation of a
structure: `kst.relation` (`as.relation`) and `daks.relation` (`state2imp`),
also useful for a structure from an expert. `learning_spaces` has a
`state2imp` too, but in version 0.2.0 it is a stub that returns `{}`; it is
not offered, and a test notices if it gets implemented.

## 2026-12-15: A second method for deriving a relation (pks ita)

IITA in DAKS and learning_spaces is one method in two packages. The graph
project (task T9) needs two different methods over the same responses, and a
user choosing a method, not only a package, needs them too. `pks.ita` adds
item tree analysis: a link a -> b is accepted when at most L respondents
solved b without a, with L chosen by the method (or given) so that the
relation stays transitive. It models no careless errors or lucky guesses.

On the simulated chain both methods find a -> b -> c. On PISA 2003
(`examples/data/pisa.csv`, the same data as `DAKS::pisa` and the graph
project's demo) they differ: IITA finds 9 links, ITA (L = 15) finds 5, all of
them among IITA's. A test keeps this difference.

The result has the same form as IITA's, plus the threshold, how it was chosen
and the number of counterexamples per link. The graph side accepts only the
analyses listed in its adapter; adding `pks.ita` there is one entry.

## 2026-12-06: Several packages per step, checked against each other

The professor asked that the user picks the package for every step. Each
step that had one package now has more:

| Step | Analyses |
|---|---|
| derive a structure | `daks.iita` (R), `learning_spaces.iita` (Python) |
| build a structure | `kst.space`, `daks.space` (R), `learning_spaces.space` (Python) |
| check fit | `kst.validate`, `pks.blim` |
| assess respondents | `kst.assess`, `pks.assess` |

Where packages implement the same method, tests require identical results:
the three space builders give the same states in the same order on a chain
with an isolated item, a cycle and an empty relation, and IITA in DAKS and
learning_spaces (a Python port of DAKS) agree on pairs, diff values, error
rate and the selected candidate for all three versions. This checks the
integration of both packages at once. Shared parameters (IITA `version`,
BLIM `method`) are described once, so the user sees the same choice
whichever package they pick.

Found while integrating learning_spaces:

- It calls `sys.exit()` on bad input, which would stop the whole platform;
  `PythonRunner` now turns `SystemExit` into an analysis error, and the
  analysis checks its input first.
- Its `imp2state` has the same trap as DAKS: given only direct links it
  silently returns wrong states, so the relation is closed first
  (`PrerequisiteRelation.transitive_closure`).
- It counts the selected candidate from 0; reported from 1 like DAKS.
- It is not on PyPI; it is installed from GitHub, pinned to a commit.

## 2026-12-06: Pipelines are chosen whole and checked before running

As agreed with the professor, the user picks every step before running. A
pipeline is plain JSON (steps with analysis, parameters and input sources),
so the same description can come from the interface, an HTTP API or an MCP
client. Two functions keep impossible combinations out:

- `next_options(steps, data)` returns only the analyses whose every input
  can be fed by the data or by an earlier step's output, with the possible
  sources per input. An interface built on it never offers a step that
  cannot run.
- `validate(spec, data)` checks the whole pipeline (analyses, parameters,
  inputs, sources, kinds, order) and lists every problem. `run_pipeline`
  runs nothing unless the list is empty, because a pipeline may also come
  from somewhere other than the interface.

Inputs are bound explicitly (`"relation": "derive"`), not guessed by kind,
so a pipeline with two structures of the same kind stays unambiguous and the
provenance says exactly which output fed which step. Only outputs that are
structures (`CHAINABLE`) can feed later steps; fit measures and assessments
are end results.

## 2026-12-06: Every parameter is described and checked before running

Each analysis lists its parameters (`Parameter`: type, default, allowed
values, meaning) instead of only default values, and every kind of input and
output has a description (`kinds.py`). From this one description:

- `run_analysis` checks parameters before the script runs: an unknown name,
  a wrong type or a value outside the allowed ones is a `ParameterError`
  with a clear message, and never reaches R;
- `Analysis.describe()` and `catalogue()` give the list of functions per
  step with descriptions, which the interface needs so that the user can pick
  the function for every step before running (`python -m ksplatform
  catalogue` prints it);
- `Analysis.parameters_schema()` gives JSON Schema, which the MCP
  description of each analysis needs.

`default_params` remains as a property derived from the descriptions.

## 2026-12-06: Two assessments with the same output form

Assessing respondents is offered by two packages with different methods, and
both return the same form (state, outer fringe, inner fringe per respondent),
so their results can be compared directly:

- `kst.assess` (`kassess`) is deterministic: it simulates an adaptive test
  answered from the response pattern. A pattern that is not a state ends in a
  nearby state that depends on the order of the questions.
- `pks.assess` fits a BLIM and takes the most probable state, with its
  probability, so careless errors and lucky guesses are weighed by the model.

On the example data they agree for 198 of 200 respondents; both differences
are patterns that are not states (e.g. `{b, d}`: kst assumes a careless error
on `a` and gives `{a, b, d}`, the BLIM finds a lucky guess on `b` likelier and
gives `{d}`).

Fringes come from each package's own functions (`kfringe_outer` /
`kfringe_inner`, `getKFringe`) and are tested against the definition.
`predict.blim` exists from pks 0.7-0, so the Docker image now takes packages
from a dated CRAN snapshot (2026-11-02) instead of the base image's older one.

## 2026-12-06: Own repository, delivered to the graph project

The platform is the SOTIS course project and is graded separately, so it
moved out of the shared knowledge graph repository into this one, with its
history. The graph project includes it as a git submodule at `platform/`, the
path its tools already use. The contract between the two is JSON and is
written down in `graph-integration.md`.

Delivery to the graph project is planned as a microservice (a Docker
container with an HTTP API) rather than a Python library: as a library,
every user would need R and all R packages installed, while the container
carries them.

## 2026-12-06: The user picks every step before running (planned)

Agreed with the course professor: before an analysis runs, the user chooses
the package and function for each step of the workflow (e.g. derive a
structure, then check its fit), with a description of what each function
does. The categories already group analyses by step; what is missing is a
description of every parameter (type, allowed values, meaning) and a way to
describe a workflow of several steps. The same parameter descriptions are
needed for an MCP description of every analysis, also suggested by the
professor.

## 2026-11-20: Analyses are grouped by the question they answer

Every analysis has a `category` (derive a structure, build a structure,
inspect properties, fit to data, assess respondents, simulate). The same
question is often answered by several packages; the interface will let the
user pick the question first and the package second, as the project task
asks ("the user can choose any of the packages").

## 2026-11-20: One input kind for knowledge structures and spaces

A knowledge space is a knowledge structure, and the fit analyses accept any
structure, so both use `KnowledgeStructure` (`knowledge_structure`). It
requires the empty and the full state, as the definition does.

## 2026-11-20: Notes on the fit analyses

- `kst::kvalidate` only accepts a structure. Gamma and VC are computed on the
  prerequisite relation the structure implies.
- `pks::blim` matches columns by position; the script reorders responses to
  the structure's item order. Tested by shuffling columns.
- With few items a BLIM can be saturated (as many parameters as free pattern
  frequencies): the likelihood is then equal for any structure, and a wrong
  structure only shows as implausible error rates. Prefer the `kst.validate`
  measures for comparing structures on small tests.

## 2026-11-20: Extension without modification (open/closed principle)

New packages and functions must be addable without editing existing code,
so that working analyses cannot be broken by adding new ones. Three
extension points, each with a small contract:

| To add | Add | Contract |
|---|---|---|
| an analysis | a module in `core/ksplatform/analyses/` + a script | module-level `ANALYSIS`, discovered automatically |
| a way to execute code (another language, an R service) | a `Runner` subclass | `run(payload) -> RunnerOutput` |
| a kind of input (Q-matrix, knowledge space) | a class | `AnalysisInput`: `kind`, `content_hash`, `to_payload()` |

Analyses declare which input kinds they accept and which output kind they
produce. The platform checks inputs before running and can chain analyses
(e.g. IITA result → `kst.space`) by kind, without knowing the packages.
How to add an analysis: `tools/README.md`.

## 2026-11-20: Core is independent of the web framework

The frontend may be built in Django, which is not decided yet. Data loading,
running analyses and recording provenance live in `core/ksplatform/`, which
imports no web framework. Whatever framework is chosen calls this package.

## 2026-11-20: R packages are called through Rscript with JSON files

Each analysis is one script in `r/`, run as
`Rscript <script>.R <input.json> <output.json>`. The script always writes an
envelope with `status`, `result` or `error`, and `environment` (R and package
versions).

- Simple and easy to debug: every script can be run by hand.
- Package versions come from the script itself, so provenance is exact.
- Alternatives (rpy2, an R service with Plumber) can replace the runner later
  without touching the scripts' input and output format.

## 2026-11-20: Pair direction

`(a, b)` means *a is a prerequisite of b*, the same as `ks:prerequisiteOf` in
the group's knowledge graph. Checked by running the packages on simulated
data: DAKS and kst use the same direction, so results are not flipped.
DAKS refers to items by column index; scripts map them back to item ids.

## 2026-11-20: Everything in English

Folder names, code, comments and documentation are in English.
