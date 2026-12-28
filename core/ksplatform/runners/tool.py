"""Runs an analysis in a tool (tools/README.md): a container that answers over HTTP, or a
folder on this computer, run by the same serve.py without a server."""

from __future__ import annotations

import importlib.util
import json
from functools import cache
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .base import AnalysisError, Runner, RunnerOutput


class ToolUnavailable(AnalysisError):
    """The tool does not answer, or answers something that is not the protocol."""


def call_tool(url: str, path: str, body: dict | None = None, timeout: float = 5) -> dict:
    """GET (without a body) or POST to the tool at `url`, or the same of a tool in a folder."""
    if "://" not in url:
        tool = _in_folder(url)
        return tool.described if body is None else tool.run(body["analysis"], body["payload"])
    request = Request(url.rstrip("/") + path, data=None if body is None else json.dumps(body).encode(),
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=timeout) as response:
            answer = json.loads(response.read())
    except HTTPError as error:
        try:
            reason = json.loads(error.read())["error"]
        except (ValueError, KeyError, TypeError):
            reason = error.reason
        raise ToolUnavailable(f"the tool at {url} refused {path}: {reason}") from error
    except TimeoutError as error:
        raise ToolUnavailable(f"the tool at {url} did not answer within {timeout:g} s") from error
    except (URLError, OSError) as error:
        raise ToolUnavailable(f"the tool at {url} does not answer ({getattr(error, 'reason', error)})") from error
    except ValueError as error:
        raise ToolUnavailable(f"the tool at {url} did not answer with JSON") from error
    if not isinstance(answer, dict):
        raise ToolUnavailable(f"the tool at {url} did not answer with a JSON object")
    return answer


@cache
def _in_folder(folder: str):
    here = Path(folder)
    server = next((p for p in (here / "serve.py", here.parent / "serve.py") if p.is_file()), None)
    if server is None or not (here / "tool.json").is_file():
        raise ToolUnavailable(f"there is no tool in {folder}: it needs tool.json, and serve.py there or one folder up")
    spec = importlib.util.spec_from_file_location("ksplatform_tool_server", server)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    try:
        return module.Tool(here / "tool.json")
    except (ValueError, KeyError, TypeError) as error:
        raise ToolUnavailable(f"tool.json in {folder} cannot be read: {error!r}") from error


class ToolRunner(Runner):
    """Sends the payload to a tool; `needed` are the fields its result must have to be shown."""

    def __init__(self, url: str, analysis_id: str, needed: tuple[str, ...] = (), timeout: float = 660) -> None:
        self.url, self.analysis_id, self.needed, self.timeout = url, analysis_id, needed, timeout

    def run(self, payload: dict) -> RunnerOutput:
        envelope = call_tool(self.url, "/run", {"analysis": self.analysis_id, "payload": payload}, self.timeout)
        if envelope.get("status") != "ok":
            raise AnalysisError(f"{self.analysis_id}: {envelope.get('error', 'unknown error')}")
        result, environment = envelope.get("result"), envelope.get("environment")
        if not isinstance(result, dict) or not isinstance(environment, dict):
            raise AnalysisError(f"{self.analysis_id}: the tool gave no result or no environment")
        missing = [name for name in self.needed if name not in result]
        if missing:
            raise AnalysisError(f"{self.analysis_id}: the tool's result lacks {', '.join(missing)}")
        return RunnerOutput(result=result, environment=environment)
