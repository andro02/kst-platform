"""Tools: analyses from other containers. The tools here are the real templates and the real
serve.py, started as processes; tests/test_cdm.py does the same for the CDM tool."""

import json
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

from conftest import requires_local_r, requires_r
from ksplatform import AnalysisError, ParameterError, ResponseDataset, get_analysis, list_analyses, run_analysis, tool_problems
from ksplatform.__main__ import main
from ksplatform.analyses import _tools
from ksplatform.pipelines import next_options, run_pipeline
from ksplatform.runners.tool import ToolUnavailable, call_tool

ROOT = Path(__file__).resolve().parents[1]
CHAIN = ResponseDataset.from_csv_bytes(b"a,b,c\n1,0,0\n1,1,0\n1,1,1\n0,0,0\n0,1,0\n")


def start(folder: Path):
    """serve.py in `folder`, on a free port: (process, address)."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    process = subprocess.Popen([sys.executable, "serve.py"], cwd=folder, env={"PORT": str(port), "PATH": "/usr/bin:/bin:/usr/local/bin"},
                               stdout=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            call_tool(url, "/describe")
            return process, url
        except ToolUnavailable:
            time.sleep(0.05)
    process.kill()
    raise RuntimeError("the tool did not start")


@pytest.fixture
def serve(tmp_path, monkeypatch):
    """Starts copies of a tool's folder, as its author would build them, and tells the platform."""
    before, started, urls = _tools.addresses(), [], []

    def go(name: str, change=None) -> str:
        folder = tmp_path / f"{name}-{len(started)}"
        shutil.copytree(ROOT / "tools" / name, folder)
        shutil.copy(ROOT / "tools" / "serve.py", folder)
        shutil.copy(ROOT / "tools" / "common.R", folder)
        if change:
            described = json.loads((folder / "tool.json").read_text())
            change(described, folder)
            (folder / "tool.json").write_text(json.dumps(described))
        process, url = start(folder)
        started.append(process)
        urls.append(url)
        monkeypatch.setenv("KST_TOOLS", ",".join([*before, *urls]))
        _tools.forget()
        return url

    yield go
    for process in started:
        process.kill()
        process.wait()
    _tools.forget()


@pytest.mark.parametrize("template", ["template-python", pytest.param("template-r", marks=requires_local_r)])
def test_a_template_works_as_it_is(serve, template):
    before = {a.id for a in list_analyses()}
    serve(template)
    assert {a.id for a in list_analyses()} - before == {"example.strict"} and tool_problems() == []

    run = run_analysis("example.strict", {"responses": CHAIN})
    assert run.result["pairs"] == [["a", "c"], ["b", "c"]]              # one student solved b without a
    assert run.params == {"tolerance": 0.0} and run.package == "example"
    assert run.input_hashes == {"responses": CHAIN.content_hash} and run.environment["packages"]
    assert ["a", "b"] in run_analysis("example.strict", {"responses": CHAIN}, {"tolerance": 0.2}).result["pairs"]
    with pytest.raises(ParameterError, match="at most 0.5"):
        run_analysis("example.strict", {"responses": CHAIN}, {"tolerance": 2})


@requires_r
def test_two_tools_in_one_pipeline(serve):
    serve("template-python")
    first = {"id": "derive", "analysis": "example.strict", "inputs": {"responses": "data.responses"}}
    assert "kst.space" in [o["analysis"] for o in next_options([first], {"responses": "responses"})]
    run = run_pipeline({"steps": [first, {"id": "space", "analysis": "kst.space", "inputs": {"relation": "derive"}}]},
                       {"responses": CHAIN})
    assert len(run.steps["space"].result["states"]) == 5


def test_a_tool_that_does_not_answer_is_left_out_with_the_reason(monkeypatch):
    monkeypatch.setenv("KST_TOOLS", ",".join([*_tools.addresses(), "http://127.0.0.1:9"]))
    _tools.forget()
    assert get_analysis("daks.iita") and len(tool_problems()) == 1
    assert "http://127.0.0.1:9 does not answer" in tool_problems()[0]
    with pytest.raises(ValueError, match="Unknown analysis: example.strict.*does not answer"):
        get_analysis("example.strict")
    _tools.forget()


@pytest.mark.parametrize("template", ["template-python", pytest.param("template-r", marks=requires_local_r)])
def test_a_tool_in_a_folder_runs_without_a_server(monkeypatch, template):
    monkeypatch.setenv("KST_TOOLS", str(ROOT / "tools" / template))
    _tools.forget()
    assert [a.id for a in list_analyses()] == ["example.strict"] and tool_problems() == []
    assert run_analysis("example.strict", {"responses": CHAIN}).result["pairs"] == [["a", "c"], ["b", "c"]]
    _tools.forget()


def test_a_folder_without_a_tool_is_a_problem(monkeypatch, tmp_path):
    monkeypatch.setenv("KST_TOOLS", str(tmp_path))
    _tools.forget()
    assert list_analyses() == [] and "needs tool.json" in tool_problems()[0]
    _tools.forget()


def test_a_tool_that_stops_while_in_use(serve):
    serve("template-python")
    analysis = get_analysis("example.strict")
    analysis.runner.url = "http://127.0.0.1:9"
    with pytest.raises(AnalysisError, match="does not answer"):
        run_analysis("example.strict", {"responses": CHAIN})


@pytest.mark.parametrize("field, value, message", [
    ("output_kind", "horoscope", "does not know the kind of data horoscope"),
    ("category", "magic", "unknown category 'magic'"),
    ("id", "strict", "form package.function"),
    ("parameters", [{"name": "x", "type": "colour", "description": ""}], "unknown type 'colour'"),
    ("id", "daks.iita", "already is an analysis with that id"),
])
def test_a_wrong_description_is_explained_and_the_rest_works(serve, field, value, message):
    def change(described, folder):
        wrong = json.loads(json.dumps(described["analyses"][0]))
        wrong[field] = value
        described["analyses"].append(wrong)

    serve("template-python", change)
    assert get_analysis("example.strict") and get_analysis("daks.iita").package == "DAKS"
    assert [message in problem for problem in tool_problems()] == [True]


@pytest.mark.parametrize("script, message", [
    ("raise SystemExit('no such file')", "stopped without a result: no such file"),
    ("import sys; open(sys.argv[2], 'w').write('not json')", "not JSON"),
    ("import sys; open(sys.argv[2], 'w').write('{\"status\": \"error\", \"error\": \"Too few students.\"}')", "Too few students"),
    ("import sys; open(sys.argv[2], 'w').write('{\"status\": \"ok\", \"result\": {\"items\": []}, \"environment\": {}}')", "lacks pairs"),
    ("import time; time.sleep(5)", "did not finish within 1 s"),
])
def test_what_goes_wrong_in_a_script_is_said(serve, script, message):
    def change(described, folder):
        described["timeout"] = 1
        (folder / "strict.py").write_text(script)

    serve("template-python", change)
    with pytest.raises(AnalysisError, match=message):
        run_analysis("example.strict", {"responses": CHAIN})


def test_the_command_that_checks_a_tool(serve, capsys):
    with pytest.raises(SystemExit) as done:
        main(["tool", serve("template-python")])
    assert done.value.code == 0 and "ok: example.strict: responses (responses) -> prerequisite_relation" in capsys.readouterr().out
    with pytest.raises(SystemExit) as done:
        main(["tool", "http://127.0.0.1:9"])
    assert done.value.code == 1


@pytest.mark.django_db
def test_a_tool_appears_in_the_builder_the_api_and_mcp(serve, client, user):
    from kstmcp.tools import analysis_tool

    serve("template-python")
    assert "example.strict" in client.get("/api/catalogue").content.decode()
    assert get_analysis("example.strict").describe()["parameters_schema"]["properties"]["tolerance"]["maximum"] == 0.5
    assert analysis_tool(get_analysis("example.strict").describe(), "Derive a structure").name == "example_strict"
    from runs import services
    data = services.store_dataset(owner=user, name="chain", raw=b"a,b\n1,0\n1,1\n", filename="c.csv")
    run = services.run(user, {"steps": [{"id": "d", "analysis": "example.strict", "inputs": {"responses": "data.responses"}}]},
                       {"responses": str(data.pk)})
    assert run.status == "succeeded" and 'class="hasse' in client.get(f"/runs/{run.pk}").content.decode()


@pytest.mark.django_db
def test_the_builder_says_that_a_tool_is_missing(client, monkeypatch):
    monkeypatch.setenv("KST_TOOLS", ",".join([*_tools.addresses(), "http://127.0.0.1:9"]))
    _tools.forget()
    assert "Some analyses are not available right now" in client.get("/pipelines/new").content.decode()
    _tools.forget()
