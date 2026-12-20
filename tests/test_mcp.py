"""The MCP server: tools described from the catalogue, running analyses through the platform's API.

The platform is the real Django application (through Django's test client);
the MCP side is the real server, reached by the MCP SDK's in-memory client.
"""

import json
from pathlib import Path

import anyio
import pytest

from conftest import requires_r
from kstmcp.platform import Platform, PlatformError
from kstmcp.tools import FIXED_TOOLS, Tools, tool_name
from ksplatform import list_analyses
from runs.models import ApiToken, PipelineRun

mcp = pytest.importorskip("mcp")

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
CHAIN_CSV = (EXAMPLES / "data" / "chain_example.csv").read_text()


def django_sender(django_client):
    def send(method, path, body, headers):
        extra = {"headers": {k: v for k, v in headers.items() if k not in ("Content-Type", "Accept")}}
        kwargs = {"data": body or b"", "content_type": headers.get("Content-Type", "application/octet-stream")}
        response = getattr(django_client, method.lower())(path, **kwargs, **extra) if method != "GET" \
            else django_client.get(path, **extra)
        return response.status_code, response.content
    return send


@pytest.fixture
def platform(anonymous_client, user, monkeypatch):
    # The in-memory MCP client runs the server inside an event loop; the Django test
    # client then runs there too, which Django allows only when told so.
    monkeypatch.setenv("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
    return Platform("http://kst.test", ApiToken.issue(user).key, send=django_sender(anonymous_client))


@pytest.fixture
def tools(platform):
    return Tools(platform)


def call(server, name, arguments=None):
    from mcp.client.client import Client

    async def go():
        async with Client(server) as client:
            return await client.call_tool(name, arguments or {})
    return anyio.run(go)


def listed(server):
    from mcp.client.client import Client

    async def go():
        async with Client(server) as client:
            return (await client.list_tools()).tools, client.instructions
    return anyio.run(go)


# --- descriptions ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_every_analysis_is_a_tool_described_from_the_catalogue(tools):
    by_name = {t.name: t for t in tools.all()}
    for analysis in list_analyses():
        assert tool_name(analysis.id) in by_name
    assert {t.name for t in FIXED_TOOLS} <= set(by_name)

    iita = by_name["daks_iita"]
    assert "Package DAKS, function iita()" in iita.description
    assert "a is a prerequisite of b" in iita.description            # what it returns
    assert "2 (corrected IITA)" in iita.description and "Default: 2." in iita.description
    assert iita.input_schema["required"] == ["responses"]
    assert iita.input_schema["properties"]["version"]["enum"] == [1, 2, 3]
    assert iita.input_schema["additionalProperties"] is False

    validate = by_name["kst_validate"]
    assert validate.input_schema["required"] == ["structure", "responses"]


@pytest.mark.django_db(transaction=True)   # the MCP server reaches the database from its own task
def test_the_mcp_server_lists_the_tools_with_instructions(platform):
    from kstmcp.server import create_server

    found, instructions = listed(create_server(platform, in_thread=False))
    names = {t.name for t in found}
    assert {"daks_iita", "pks_blim", "run_pipeline", "upload_dataset"} <= names
    assert "prerequisite" in instructions
    read_only = {t.name for t in found if t.annotations.read_only_hint}
    assert "list_datasets" in read_only and "run_pipeline" not in read_only and "daks_iita" not in read_only


def test_the_descriptions_can_be_printed_without_a_key(capsys, monkeypatch, settings):
    from kstmcp import __main__ as entry

    monkeypatch.setattr(entry, "Platform", lambda url, token: Platform(url, token, send=lambda *a: (
        200, json.dumps({"categories": []}).encode())))
    assert entry.main(["--describe"]) == 0
    assert '"name": "run_pipeline"' in capsys.readouterr().out


def test_starting_without_a_key_explains_it(capsys, monkeypatch):
    from kstmcp import __main__ as entry

    monkeypatch.delenv("KST_PLATFORM_TOKEN", raising=False)
    assert entry.main([]) == 1
    assert "Account page" in capsys.readouterr().err


# --- working with data and analyses ---------------------------------------------------------


@pytest.mark.django_db
def test_upload_and_list_data(tools, user):
    uploaded = tools.call("upload_dataset", {"name": "Chain example", "format": "csv", "content": CHAIN_CSV})
    assert uploaded["dataset"]["kind"] == "responses"
    listed_data = tools.call("list_datasets", {})["datasets"]
    assert [d["name"] for d in listed_data] == ["Chain example"]
    assert listed_data[0]["source"] == "MCP"

    relation = json.dumps({"items": ["a", "b"], "pairs": [["a", "b"]]})
    assert tools.call("upload_dataset", {"name": "r", "format": "json", "content": relation})["dataset"]["kind"] \
        == "prerequisite_relation"
    with pytest.raises(PlatformError, match="not JSON"):
        tools.call("upload_dataset", {"name": "bad", "format": "json", "content": "{"})
    with pytest.raises(PlatformError):
        tools.call("upload_dataset", {"name": "bad", "format": "csv", "content": "a,b\n1,7\n"})


@requires_r
@pytest.mark.django_db(transaction=True)   # the MCP server reaches the database from its own task
def test_run_one_analysis_through_mcp(platform, tools, user):
    from kstmcp.server import create_server

    dataset = tools.call("upload_dataset", {"name": "chain", "format": "csv", "content": CHAIN_CSV})["dataset"]
    result = call(create_server(platform, in_thread=False), "daks_iita", {"responses": dataset["id"], "version": 1})
    assert not result.is_error
    answer = result.structured_content
    step = answer["steps"]["result"]
    assert answer["status"] == "succeeded" and step["package"] == "DAKS" and step["params"] == {"version": 1}
    assert ["a", "b"] in step["result"]["pairs"] and ["b", "c"] in step["result"]["pairs"]
    assert answer["page"] == f"http://kst.test/runs/{answer['run_id']}"
    assert PipelineRun.objects.get(pk=answer["run_id"]).owner == user     # in the person's account


@requires_r
@pytest.mark.django_db
def test_build_check_and_run_a_pipeline(tools):
    dataset = tools.call("upload_dataset", {"name": "chain", "format": "csv", "content": CHAIN_CSV})["dataset"]
    data = {"responses": dataset["id"]}
    steps = [{"id": "derive", "analysis": "pks.ita", "inputs": {"responses": "data.responses"}}]
    offered = {o["analysis"] for o in tools.call("next_steps", {"steps": steps, "data": data})["options"]}
    assert "kst.space" in offered

    steps += [{"id": "space", "analysis": "kst.space", "inputs": {"relation": "derive"}},
              {"id": "fit", "analysis": "kst.validate", "inputs": {"structure": "space", "responses": "data.responses"}}]
    assert tools.call("check_pipeline", {"steps": steps, "data": data})["ok"] is True
    answer = tools.call("run_pipeline", {"steps": steps, "data": data})
    assert list(answer["steps"]) == ["derive", "space", "fit"]
    assert answer["steps"]["fit"]["output_kind"] == "fit_measures"

    assert tools.call("get_run", {"run_id": answer["run_id"]})["steps"]["fit"] == answer["steps"]["fit"]
    assert tools.call("list_runs", {})["runs"][0]["id"] == answer["run_id"]


@pytest.mark.django_db(transaction=True)   # the MCP server reaches the database from its own task
def test_problems_come_back_as_a_tool_error(platform, tools):
    from kstmcp.server import create_server

    dataset = tools.call("upload_dataset", {"name": "chain", "format": "csv", "content": CHAIN_CSV})["dataset"]
    wrong = [{"id": "space", "analysis": "kst.space", "inputs": {"relation": "data.responses"}}]
    result = call(create_server(platform, in_thread=False), "run_pipeline", {"steps": wrong, "data": {"responses": dataset["id"]}})
    assert result.is_error and "relation" in result.content[0].text

    result = call(create_server(platform, in_thread=False), "daks_iita", {"responses": "00000000-0000-0000-0000-000000000000"})
    assert result.is_error


@requires_r
@pytest.mark.django_db
def test_run_a_saved_pipeline(tools, user):
    from runs import services

    saved = services.save_pipeline(user, "Derive", {"steps": [
        {"id": "derive", "analysis": "daks.iita", "inputs": {"responses": "data.responses"}}]})
    assert tools.call("list_saved_pipelines", {})["pipelines"][0]["name"] == "Derive"
    dataset = tools.call("upload_dataset", {"name": "chain", "format": "csv", "content": CHAIN_CSV})["dataset"]
    answer = tools.call("run_saved_pipeline", {"pipeline_id": str(saved.pk), "data": {"responses": dataset["id"]}})
    assert answer["status"] == "succeeded"


@pytest.mark.django_db
def test_a_wrong_key_is_explained(anonymous_client):
    tools = Tools(Platform("http://kst.test", "wrong", send=django_sender(anonymous_client)))
    with pytest.raises(PlatformError, match="Account page"):
        tools.call("list_datasets", {})


@pytest.mark.django_db
def test_people_only_see_their_own_data_through_mcp(tools, anonymous_client, other_user):
    tools.call("upload_dataset", {"name": "mine", "format": "csv", "content": CHAIN_CSV})
    theirs = Tools(Platform("http://kst.test", ApiToken.issue(other_user).key, send=django_sender(anonymous_client)))
    assert theirs.call("list_datasets", {})["datasets"] == []


def test_tools_json_is_up_to_date(capsys):
    """mcp-server/tools.json, the tools for reading, is what the server would list now."""
    from kstmcp import __main__ as entry

    assert entry.main(["--describe", "--local"]) == 0
    current = json.loads(capsys.readouterr().out)
    stored = json.loads((Path(__file__).resolve().parents[1] / "mcp-server" / "tools.json").read_text())
    assert stored == current, "run: python -m kstmcp --describe --local > mcp-server/tools.json"


@pytest.mark.django_db
def test_latest_publications(tools):
    answer = tools.call("latest_publications", {"limit": 5})
    assert "Knowledge space theory" in [t["name"] for t in answer["topics"]] and answer["publications"] == []
