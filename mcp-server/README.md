# MCP server for the KST platform

Lets an AI assistant that speaks the [Model Context Protocol](https://modelcontextprotocol.io)
use the platform: store data, choose analyses, run them alone or as a pipeline, and read
the results with their provenance. The assistant works through the platform's HTTP API
with a person's key, so everything it uploads or runs is in that person's account and can
be seen on the web too.

## Tools

Every analysis on the platform is a tool, named like its id with `_` for `.`
(`daks.iita` → `daks_iita`). Its description, inputs and parameters come from the
platform's catalogue, the same descriptions the web interface shows, so an analysis
added to the platform is a tool here with no change. Besides them:

| Tool | What it does |
|---|---|
| `list_analyses` | every analysis, grouped by the question it answers |
| `list_datasets`, `upload_dataset` | the person's data; upload responses (CSV) or a structure (JSON) |
| `next_steps`, `check_pipeline`, `run_pipeline` | build a pipeline step by step, check it, run it |
| `list_runs`, `get_run` | earlier runs with results and provenance |
| `list_saved_pipelines`, `run_saved_pipeline` | pipelines saved on the web, run on data chosen now |
| `latest_publications` | the newest publications on the followed topics, from the literature page |

Every tool's full description and JSON Schema is in [`tools.json`](tools.json) (a test
keeps it current). Tools that only read are marked `readOnlyHint`.

## Start it

1. On the platform, open **Account** and make a key.
2. Install the server (Python 3.11+; R is not needed, analyses run on the platform):

   ```bash
   pip install -e ".[mcp]"          # from the repository root
   ```

3. Add it to the assistant's MCP settings. Most desktop assistants take a JSON entry
   like this one:

   ```json
   {
     "mcpServers": {
       "kst-platform": {
         "command": "python",
         "args": ["-m", "kstmcp"],
         "env": {
           "KST_PLATFORM_URL": "http://localhost:8000",
           "KST_PLATFORM_TOKEN": "<the key>"
         }
       }
     }
   }
   ```

The server speaks MCP over stdio. `python -m kstmcp --describe` prints the tools as the
running platform describes them; `--describe --local` takes them from the installed core.

## Example

Asked "Which items of the PISA data are prerequisites of which, and in which state is each
student?", an assistant can call `upload_dataset` with the CSV, then `run_pipeline` with
`daks.iita` → `kst.space` → `pks.assess`, and answer with the relation, the knowledge
states and the link to the run's page.

## Code

- `kstmcp/tools.py`: the tools, their descriptions and what each does; independent of the
  MCP library.
- `kstmcp/platform.py`: the platform's HTTP API, with the key.
- `kstmcp/server.py`: the tools served with the MCP Python SDK (version 2).
- Tests: `tests/test_mcp.py` runs the real server through the SDK's in-memory client
  against the real platform application.
