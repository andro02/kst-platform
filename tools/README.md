# Tools: how packages are added to the platform

Every package the platform analyses with is a **tool**: a folder with a description of its
analyses, a script for each, and a container of its own, with its own language and versions.
The platform's own image has none of them; it asks each tool what it offers. From the answer
the analyses appear by themselves in the builder (with a form for every parameter), in
pipelines, in the HTTP API and as MCP tools. The platform's code does not change.

| Tool | Package | Analyses |
|---|---|---|
| `kst/` | kst (R) | `kst.space`, `kst.relation`, `kst.validate`, `kst.assess` |
| `daks/` | DAKS (R) | `daks.iita`, `daks.space`, `daks.relation` |
| `pks/` | pks (R) | `pks.ita`, `pks.blim`, `pks.assess` |
| `learning_spaces/` | learning_spaces (Python) | `learning_spaces.iita`, `learning_spaces.space` |
| `cdm/` | CDM (R) | `cdm.din` |
| `template-r/`, `template-python/` | start here | |

## Add a package

You write three things: `tool.json`, a script per analysis and a `Dockerfile`. `serve.py`, and
`common.R` for R, are ready and you do not edit them.

1. **Copy a template**: `template-r/` or `template-python/`, to `tools/<package>/` in this
   repository or to a folder of your own anywhere. In a folder of your own, also copy
   `serve.py` (and `common.R` for R) from here into it.
2. **Describe the analyses** in `tool.json` ([below](#tooljson)).
3. **Write a script for each** ([below](#the-script)).
4. **Install the package in the `Dockerfile`**, with its version.
5. **Connect it**, in one of two ways:

   *In this repository*, so everyone gets it. Compare with `pks/`. In its `Dockerfile` the
   paths start at the repository's root (`COPY tools/serve.py tools/common.R tools/pks/ ./`).
   In `docker-compose.yml` add a service like `pks`, and its name to the two lists at the top
   (`x-tools`, `x-after-tools`). Then:

   ```bash
   docker compose build <service>
   docker compose up web literature
   ```

   *On its own*, without any change here:

   ```powershell
   docker build -t my-tool .
   docker run --rm -p 127.0.0.1:9000:9000 my-tool
   # in another window, in the platform's folder:
   $env:KST_MORE_TOOLS = "http://host.docker.internal:9000"; docker compose up web literature
   ```
6. **Let the platform check it**, while the tool runs:

   ```bash
   docker compose run --rm web python -m ksplatform tool http://<service>:9000
   docker compose run --rm web python -m ksplatform tool http://host.docker.internal:9000   # on its own
   ```

   It prints `ok:` for every analysis it can use and `problem:` with the reason otherwise.
   The builder shows the same reasons.
7. **Test it on data with a known answer** ([what to check](#before-you-trust-a-package)).
   For a tool in this repository add `tests/test_<package>.py` and its analyses to
   `tests/test_registry.py`, and regenerate the list of MCP tools, in
   `mcp-server/`: `python -m kstmcp --describe --local > tools.json`.

Another function of a package that is already here is only steps 2, 3 and 7, in its folder.
After any change in a tool's folder: `docker compose up --build web literature`.

## `tool.json`

```json
{
  "name": "Example",
  "analyses": [{
    "id": "example.strict",
    "category": "derive_structure",
    "package": "example",
    "function": "strict",
    "description": "What it does and how it differs from other analyses for the same question.",
    "inputs": {"responses": "responses"},
    "output_kind": "prerequisite_relation",
    "parameters": [{"name": "tolerance", "type": "number", "description": "...", "default": 0.0,
                    "minimum": 0, "maximum": 0.5}],
    "command": ["python3", "strict.py"]
  }]
}
```

- `id` is `package.function`; it must be new.
- `category` is the question it answers: `derive_structure`, `build_structure`,
  `structure_properties`, `data_fit`, `assessment` or `simulation` (`CATEGORIES` in
  `core/ksplatform/analyses/_base.py`).
- `inputs` are names you choose, each with a kind of data; `output_kind` is the kind of the
  result ([kinds](#kinds-of-data)).
- `description` is what a person reads when choosing: say how it differs from the others.
- `parameters`: `type` is `integer`, `number`, `string` or `boolean`; `choices` are
  `[{"value", "label"}]`. The platform checks values before it calls the tool.
- `command` is started as `<command> <input.json> <output.json>`; `timeout` (seconds, next to
  `name`) limits it, 600 if not set.

## The script

It is started as `<command> <input.json> <output.json>`. The input has every declared input by
name, and the parameters:

```json
{"responses": {"items": ["a", "b"], "matrix": [[1, 0], [1, 1]]}, "params": {"tolerance": 0.0}}
```

It writes `{"status": "ok", "result": {...}, "environment": {...}}`, or
`{"status": "error", "error": "..."}` with a text that tells the person what is wrong with the
data. `environment` is the version of the language and of every package the result depends on.
In R, `common.R` does all of this and you write only the function:

```r
source(if (file.exists("common.R")) "common.R" else "../common.R")

run_analysis(packages = c("pks"), analysis = function(input) {
  # input$<input name> holds each input, input$params the parameters
  list(...)  # the result; becomes JSON
})
```

It also has helpers for the inputs: `response_frame()`, `aligned_responses()` (responses in a
given item order), `relation_matrix()`, `transitive_closure()`, `structure_matrix()`,
`kst_structure()`.

## Kinds of data

| Kind | Input | Result needs |
|---|---|---|
| `responses` | `{"items", "matrix"}`: students x items, 0/1 | – |
| `q_matrix` | `{"items", "competencies", "cells"}`: items x competencies, 0/1 | – |
| `prerequisite_relation` | `{"items", "pairs", "relation_form"}`; `["a", "b"]`: a is a prerequisite of b | `items`, `pairs` |
| `knowledge_structure` | `{"items", "states"}`: 0/1 per item, with the empty and the full state | `items`, `states` |
| `fit_measures`, `blim_fit`, `assessment`, `skill_profiles` | – | see `RESULT_FIELDS` in `core/ksplatform/kinds.py` |

Relations and structures that a tool returns can feed later steps, also of other packages.

**A kind that is not in this table needs a change of the platform**, whoever writes the tool:

- its description and the fields of its result in `core/ksplatform/kinds.py`;
- if it is an input, a class in `core/ksplatform/structures.py` (`kind`, `content_hash`,
  `to_payload()`), and in `CHAINABLE` in `pipelines.py` if one step gives it to another;
- if it is a result, a page in `web/ui/templates/ui/results/<kind>.html` (without one the
  result is shown as plain data);
- if people upload it, reading it in `core/ksplatform/importing.py` and its kind in
  `web/runs/models.py`.

The Q-matrix and the skill profiles were added this way for `cdm.din`.

## Before you trust a package

Packages for the same theory differ in what they assume, and most do not say when the
assumption is broken: they return a wrong result without an error. Run yours on data whose
answer you know and check:

- the direction of pairs (here `["a", "b"]` means a is a prerequisite of b);
- whether it needs a transitively closed or reflexive relation;
- whether it matches columns by name or by position;
- how it handles missing values, and what it does with input it does not accept.

Write what you found at the top of the script. Examples from the packages here:
[docs/package-integration.md](../docs/package-integration.md).

## Without Docker

When `KST_TOOLS` is not set, the platform runs the folders in `tools/` on this computer, with
the R and Python packages installed on it (`Rscript` must be on the path; for learning_spaces
`pip install -r tools/learning_spaces/requirements.txt`). `KST_TOOLS` can also hold paths of
folders, separated by commas like addresses.

## The protocol

`serve.py` speaks it for you; a tool can also implement it itself.

- `GET /describe` returns `tool.json` without the commands, plus `"protocol": 1`.
- `POST /run` takes `{"analysis": id, "payload": {<input>: ..., "params": {...}}}` and returns
  what the script wrote: `{"status": "ok", "result", "environment"}` or
  `{"status": "error", "error"}`. `environment` holds the language version and
  `"packages": {name: version}`, and is kept with every result.

A tool that does not answer is left out of the catalogue and the builder says so; the rest of
the platform works. The tool's port needs no protection inside Docker, but do not publish it
to a network: it runs analyses for anyone who asks. A tool gets the responses without names
or codes of students.
