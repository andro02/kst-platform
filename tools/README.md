# Tools: analyses in their own containers

A tool adds analyses to the platform from its own container, with its own language,
packages and versions. Its author does not change the platform or rebuild its image; the
platform only needs the tool's address. The analyses then appear by themselves in the
builder (with a form for every parameter), in pipelines, in the HTTP API and as MCP tools.

`cdm/` is such a tool: the R package CDM (DINA and DINO models). The packages kst, DAKS,
pks and learning_spaces are still part of the platform's own image.

## Make a tool

1. Copy `template-python/` or `template-r/` to a folder of your own, anywhere, and add
   `serve.py` from this folder (and `../r/common.R` for R). `serve.py` needs only
   Python 3.9 or newer, and you do not edit it.
2. Describe your analyses in `tool.json` (below) and write a script for each.
3. Build and start it, and let the platform check it:

   ```bash
   docker build -t my-tool .
   docker run --rm -p 127.0.0.1:9000:9000 my-tool
   # in the platform's repository, while the tool runs:
   docker compose run --rm web python -m ksplatform tool http://host.docker.internal:9000
   ```

   It prints `ok:` for every analysis it can use and `problem:` with the reason otherwise.
4. Add it to the platform. A tool that runs on its own needs only its address:

   ```powershell
   $env:KST_MORE_TOOLS = "http://host.docker.internal:9000"; docker compose up web literature
   ```

   One that belongs to the platform is a service in `docker-compose.yml`, like `cdm`, with
   its address in `KST_TOOLS`.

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
  `structure_properties`, `data_fit`, `assessment` or `simulation`.
- `parameters`: `type` is `integer`, `number`, `string` or `boolean`; `choices` are
  `[{"value", "label"}]`. The platform checks values before it calls the tool.
- `command` is started as `<command> <input.json> <output.json>`; `timeout` (seconds, next to
  `name`) limits it, 600 if not set.

## Kinds of data

| Kind | Input | Result needs |
|---|---|---|
| `responses` | `{"items", "matrix"}`: students x items, 0/1 | – |
| `q_matrix` | `{"items", "competencies", "cells"}`: items x competencies, 0/1 | – |
| `prerequisite_relation` | `{"items", "pairs", "relation_form"}`; `["a", "b"]`: a is a prerequisite of b | `items`, `pairs` |
| `knowledge_structure` | `{"items", "states"}`: 0/1 per item, with the empty and the full state | `items`, `states` |
| `fit_measures`, `blim_fit`, `assessment`, `skill_profiles` | – | see `RESULT_FIELDS` in `core/ksplatform/kinds.py` |

Relations and structures that a tool returns can feed later steps, also of other packages.
A kind that is not in this table needs a change of the platform: a description, a class for
the data and a page that shows it.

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
