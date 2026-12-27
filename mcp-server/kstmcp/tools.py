"""The MCP tools: what each is called, how it is described, and what it does.

Kept apart from the MCP library, so the descriptions can be read and tested
on their own. One tool per analysis is generated from the platform's catalogue
(the same descriptions the web interface shows), so a new analysis on the
platform is a new tool here without any change; a few fixed tools cover data,
pipelines and runs.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from .platform import Platform, PlatformError

INSTRUCTIONS = """\
The KST platform runs analyses from knowledge space theory packages (R: kst, DAKS, pks; \
Python: learning_spaces) on the user's data and keeps every result with its provenance.

How to work with it:
1. Find the data: list_datasets, or upload_dataset with student responses (CSV of 0/1) \
or a structure (JSON).
2. Choose analyses: list_analyses groups them by the question they answer; several packages \
often answer the same question, so tell the user which package and function you pick and why.
3. Run one analysis with its own tool (e.g. daks_iita), giving dataset ids for its inputs; \
or run several steps at once with run_pipeline, where a later step can use an earlier step's \
output. next_steps says what can follow; check_pipeline lists problems without running.
4. Every run is stored in the user's account; give the user the page link from the result.

Conventions: items are named by their ids; a pair [a, b] in a prerequisite relation means \
a is a prerequisite of b (whoever masters b also masters a); a knowledge state is a 0/1 row \
over the items in the order of `items`."""

KIND_NAMES = {
    "responses": "responses",
    "prerequisite_relation": "prerequisite relation",
    "knowledge_structure": "knowledge structure",
    "fit_measures": "fit measures",
    "blim_fit": "BLIM fit",
    "assessment": "assessment",
    "q_matrix": "Q-matrix",
    "skill_profiles": "skill profiles",
}

STEPS_SCHEMA = {
    "type": "array",
    "description": (
        "The pipeline's steps in order. Each step: id (a short name of your choice), analysis "
        "(an analysis id from list_analyses, e.g. daks.iita), inputs (for each input of the analysis: "
        "'data.<name>' for a dataset given in `data`, or the id of an earlier step whose output to use), "
        "and optionally params."
    ),
    "items": {
        "type": "object",
        "properties": {
            "id": {"type": "string"},
            "analysis": {"type": "string"},
            "inputs": {"type": "object", "additionalProperties": {"type": "string"}},
            "params": {"type": "object"},
        },
        "required": ["id", "analysis", "inputs"],
    },
}
DATA_SCHEMA = {
    "type": "object",
    "description": "The data inputs: for each name used as 'data.<name>' in the steps, the id of a dataset "
                   "(from list_datasets or upload_dataset).",
    "additionalProperties": {"type": "string"},
}
NO_ARGUMENTS = {"type": "object", "properties": {}, "additionalProperties": False}


@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict
    read_only: bool = False
    analysis: dict | None = field(default=None, repr=False)   # set for the tools that run one analysis


def describe(tools: list[Tool]) -> list[dict]:
    """The tools as MCP lists them (mcp-server/tools.json is this, for reading)."""
    return [{"name": t.name, "description": t.description, "inputSchema": t.input_schema,
             "annotations": {"readOnlyHint": t.read_only}} for t in tools]


def tool_name(analysis_id: str) -> str:
    """daks.iita -> daks_iita"""
    return analysis_id.replace(".", "_")


def _parameter_line(parameter: dict) -> str:
    line = f"- {parameter['name']}: {parameter['description']}"
    if parameter.get("choices"):
        choices = ", ".join(f"{c['value']} ({c['label']})" for c in parameter["choices"])
        line += f" Choices: {choices}."
    if parameter.get("default") is not None:
        line += f" Default: {parameter['default']}."
    return line


def analysis_tool(analysis: dict, question: str) -> Tool:
    """A tool that runs one analysis, described from the platform's own description of it."""
    takes = "\n".join(
        f"- {i['name']}: id of a dataset of kind {KIND_NAMES.get(i['kind'], i['kind'])}. {i['description']}"
        for i in analysis["inputs"]
    )
    parameters = "\n".join(_parameter_line(p) for p in analysis["parameters"])
    description = (
        f"{analysis['description']}\n\n"
        f"Package {analysis['package']}, function {analysis['function']}(); answers: {question.lower()}.\n\n"
        f"Inputs:\n{takes}\n\n"
        + (f"Parameters:\n{parameters}\n\n" if parameters else "")
        + f"Returns the {KIND_NAMES.get(analysis['output']['kind'], analysis['output']['kind'])}: "
          f"{analysis['output']['description']} The run is stored in the user's account with its provenance."
    )
    schema = analysis.get("parameters_schema") or {"properties": {}, "required": []}
    properties = {
        i["name"]: {"type": "string", "description": f"Id of a dataset of kind {KIND_NAMES.get(i['kind'], i['kind'])}."}
        for i in analysis["inputs"]
    }
    clash = set(properties) & set(schema["properties"])
    if clash:
        raise ValueError(f"{analysis['id']}: inputs and parameters share names {sorted(clash)}")
    properties.update(schema["properties"])
    return Tool(
        name=tool_name(analysis["id"]),
        description=description,
        input_schema={
            "type": "object",
            "properties": properties,
            "required": [i["name"] for i in analysis["inputs"]] + list(schema.get("required", [])),
            "additionalProperties": False,
        },
        analysis=analysis,
    )


FIXED_TOOLS = [
    Tool("list_analyses", "Every analysis the platform offers, grouped by the question it answers (derive a "
         "structure, build a structure, check fit, assess respondents), with package, function, what it takes "
         "and what it gives. Each analysis also has its own tool, named like the analysis id with _ for . "
         "(daks.iita -> daks_iita).", NO_ARGUMENTS, read_only=True),
    Tool("list_datasets", "The user's stored data: student responses and structures, with id, name, kind, "
         "items and size. Give a dataset's id to an analysis.", NO_ARGUMENTS, read_only=True),
    Tool("upload_dataset", "Store data on the platform and get its id. Responses: CSV with a header row of item "
         "ids, then one row of 0 and 1 per student (1 = solved). A prerequisite relation: JSON "
         '{"items": [...], "pairs": [["a", "b"], ...]} where ["a", "b"] means a is a prerequisite of b. '
         'A knowledge structure: JSON {"items": [...], "states": [[0, 1, ...], ...]} including the empty and '
         "the full state. A Q-matrix: CSV with the header item,<competency>,<competency>... then one row per item with "
         "1 for every competency it requires. Leave out names of students: send only the items.", {
             "type": "object",
             "properties": {
                 "name": {"type": "string", "description": "A name the user will recognise."},
                 "format": {"type": "string", "enum": ["csv", "json"], "description": "csv for responses or a Q-matrix, json for a relation or knowledge structure."},
                 "content": {"type": "string", "description": "The file's text."},
             },
             "required": ["name", "format", "content"],
             "additionalProperties": False,
         }),
    Tool("next_steps", "What can be added after the given steps: the analyses whose every input can come from "
         "the data or an earlier step, with the possible sources per input. Use it to build a pipeline step "
         "by step.", {"type": "object", "properties": {"steps": STEPS_SCHEMA, "data": DATA_SCHEMA},
                      "required": ["data"], "additionalProperties": False}, read_only=True),
    Tool("check_pipeline", "Check a pipeline without running it and list every problem (unknown analysis, wrong "
         "parameter, an input of the wrong kind, a step used before it exists).",
         {"type": "object", "properties": {"steps": STEPS_SCHEMA, "data": DATA_SCHEMA},
          "required": ["steps", "data"], "additionalProperties": False}, read_only=True),
    Tool("run_pipeline", "Run several analyses in order, where a step can use an earlier step's output (e.g. "
         "derive a relation with daks.iita, build its space with kst.space, check it with kst.validate). The "
         "pipeline is checked first; nothing runs if it has problems. Stored in the user's account.",
         {"type": "object", "properties": {"steps": STEPS_SCHEMA, "data": DATA_SCHEMA},
          "required": ["steps", "data"], "additionalProperties": False}),
    Tool("list_runs", "The user's earlier runs: id, status, analyses and when.", NO_ARGUMENTS, read_only=True),
    Tool("get_run", "One earlier run with every step's result and provenance (package versions, parameters, "
         "input hashes).", {"type": "object", "properties": {"run_id": {"type": "string"}},
                            "required": ["run_id"], "additionalProperties": False}, read_only=True),
    Tool("latest_publications", "The newest publications on knowledge space theory and related methods "
         "(cognitive diagnosis, Q-matrices, item tree analysis...), fetched regularly from OpenAlex and arXiv, "
         "newest first, with authors, venue, date, DOI link and abstract. Also lists the topics followed.",
         {"type": "object", "properties": {
             "topic": {"type": "string", "description": "Only this followed topic, by name."},
             "q": {"type": "string", "description": "Words to find in the title or abstract."},
             "days": {"type": "integer", "minimum": 1, "description": "Only publications from the last this many days."},
             "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20},
         }, "additionalProperties": False}, read_only=True),
    Tool("list_saved_pipelines", "Pipelines the user saved under a name, with their steps and the data they need.",
         NO_ARGUMENTS, read_only=True),
    Tool("run_saved_pipeline", "Run a saved pipeline on data chosen now.",
         {"type": "object", "properties": {"pipeline_id": {"type": "string"}, "data": DATA_SCHEMA},
          "required": ["pipeline_id", "data"], "additionalProperties": False}),
]


class Tools:
    """All tools for one platform and one person."""

    def __init__(self, platform: Platform) -> None:
        self.platform = platform
        self._tools: dict[str, Tool] | None = None

    def all(self) -> list[Tool]:
        if self._tools is None:
            tools = {t.name: t for t in FIXED_TOOLS}
            for group in self.platform.catalogue():
                for analysis in group["analyses"]:
                    tool = analysis_tool(analysis, group["description"])
                    tools[tool.name] = tool
            self._tools = tools
        return list(self._tools.values())

    def call(self, name: str, arguments: dict) -> dict:
        """Run a tool; the answer is JSON. Raises PlatformError when the platform refuses."""
        tools = {t.name: t for t in self.all()}
        if name not in tools:
            raise PlatformError(f"No tool {name}.")
        tool = tools[name]
        arguments = arguments or {}
        if tool.analysis is not None:
            return self._run_analysis(tool.analysis, arguments)
        return getattr(self, f"_{name}")(**arguments)

    # --- one analysis ------------------------------------------------------------------------
    def _run_analysis(self, analysis: dict, arguments: dict) -> dict:
        input_names = [i["name"] for i in analysis["inputs"]]
        missing = [n for n in input_names if not arguments.get(n)]
        if missing:
            raise PlatformError(f"Give a dataset id for {', '.join(missing)}.")
        step = {
            "id": "result",
            "analysis": analysis["id"],
            "inputs": {n: f"data.{n}" for n in input_names},
            "params": {k: v for k, v in arguments.items() if k not in input_names},
        }
        return self._report(self.platform.start({"steps": [step]}, {n: arguments[n] for n in input_names}))

    # --- fixed tools ---------------------------------------------------------------------------
    def _list_analyses(self) -> dict:
        return {"questions": [{
            "question": group["description"],
            "analyses": [{
                "id": a["id"], "tool": tool_name(a["id"]), "package": a["package"], "function": a["function"],
                "description": a["description"],
                "takes": {i["name"]: i["kind"] for i in a["inputs"]}, "gives": a["output"]["kind"],
                "parameters": [p["name"] for p in a["parameters"]],
            } for a in group["analyses"]],
        } for group in self.platform.catalogue()]}

    def _list_datasets(self) -> dict:
        return {"datasets": self.platform.datasets()}

    def _upload_dataset(self, name: str, format: str, content: str) -> dict:
        if format not in ("csv", "json"):
            raise PlatformError("format must be csv or json.")
        if format == "json":
            try:
                json.loads(content)
            except ValueError as error:
                raise PlatformError(f"The content is not JSON: {error}") from error
        filename = "".join(c if c.isalnum() or c in "-_" else "-" for c in name)[:60] or "data"
        return {"dataset": self.platform.upload(name, f"{filename}.{format}", content.encode())}

    def _next_steps(self, data: dict, steps: list | None = None) -> dict:
        return {"options": self.platform.options(steps or [], data)}

    def _check_pipeline(self, steps: list, data: dict) -> dict:
        return self.platform.check({"steps": steps}, data)

    def _run_pipeline(self, steps: list, data: dict) -> dict:
        return self._report(self.platform.start({"steps": steps}, data))

    def _list_runs(self) -> dict:
        return {"runs": [{**r, "page": self.platform.page(f"/runs/{r['id']}")} for r in self.platform.runs()]}

    def _get_run(self, run_id: str) -> dict:
        return self._report(self.platform.run(run_id))

    def _latest_publications(self, topic: str = "", q: str = "", days: int | None = None, limit: int = 20) -> dict:
        return self.platform.literature(topic=topic, q=q, days=days, limit=limit)

    def _list_saved_pipelines(self) -> dict:
        return {"pipelines": self.platform.saved_pipelines()}

    def _run_saved_pipeline(self, pipeline_id: str, data: dict) -> dict:
        saved = self.platform.saved_pipeline(pipeline_id)
        return self._report(self.platform.start(saved["spec"], data))

    def _report(self, run: dict) -> dict:
        """A run as the assistant needs it: status, where to see it, and each step's result."""
        steps = {}
        for step_id, step in run.get("results", {}).items():
            environment = step.get("environment", {})
            steps[step_id] = {
                "analysis": step["analysis_id"],
                "package": step["package"],
                "function": step["function"],
                "package_version": environment.get("packages", {}).get(step["package"]),
                "params": step["params"],
                "output_kind": step["output_kind"],
                "result": step["result"],
            }
        report = {"run_id": run["id"], "status": run["status"], "page": self.platform.page(f"/runs/{run['id']}"),
                  "steps": steps}
        if run.get("error"):
            report["error"] = run["error"]
            report["failed_step"] = run.get("failed_step")
        return report
