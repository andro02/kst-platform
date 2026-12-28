"""Analyses offered by tools: one folder and one container per package (tools/README.md).

Every analysis comes from a tool. KST_TOOLS holds their addresses, separated by commas:
http://... for a tool in a container, or the path of its folder to run it on this
computer. When KST_TOOLS is not set, all folders in tools/ run on this computer, which
is how the platform works without Docker. A tool is asked what it offers, and the
catalogue, pipelines, the interface, the API and MCP are built from its answer. A tool
that does not answer is left out, with the reason, and asked again soon.
"""

from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from ..kinds import KINDS, RESULT_FIELDS
from ..runners.tool import ToolRunner, ToolUnavailable, call_tool
from ._base import Analysis
from ._parameters import Choice, Parameter

PROTOCOL = 1
FOLDER = Path(__file__).resolve().parents[3] / "tools"
KEEP_SECONDS = 60          # how long a description is used before asking again
RETRY_SECONDS = 5          # and how soon a tool that did not answer is asked again


@dataclass(frozen=True)
class Tool:
    url: str
    name: str = ""
    analyses: tuple[Analysis, ...] = ()
    problems: tuple[str, ...] = field(default=())


_known: dict[str, tuple[float, Tool]] = {}
_lock = threading.Lock()


def folders() -> list[str]:
    """The tools in this repository, without the templates for new ones."""
    return [str(p.parent) for p in sorted(FOLDER.glob("*/tool.json")) if not p.parent.name.startswith("template")]


def addresses() -> list[str]:
    given = os.environ.get("KST_TOOLS")
    if given is None:
        return folders()
    return [url.strip().rstrip("/") for url in given.split(",") if url.strip()]


def tools() -> list[Tool]:
    """Every tool, as it described itself last."""
    found = []
    for url in addresses():
        with _lock:
            until, tool = _known.get(url, (0.0, None))
            if tool is None or time.monotonic() > until:
                tool = ask(url)
                _known[url] = (time.monotonic() + (KEEP_SECONDS if tool.analyses else RETRY_SECONDS), tool)
        found.append(tool)
    return found


def forget() -> None:
    """Ask every tool again next time."""
    with _lock:
        _known.clear()


def ask(url: str) -> Tool:
    """What the tool at `url` offers. What cannot be used is listed in `problems`, the rest works."""
    try:
        described = call_tool(url, "/describe")
    except ToolUnavailable as error:
        return Tool(url, problems=(str(error)[0].upper() + str(error)[1:] + ".",))
    name = str(described.get("name") or url)
    if described.get("protocol") != PROTOCOL:
        return Tool(url, name, problems=(f"{name}: speaks protocol {described.get('protocol')}, not {PROTOCOL}.",))
    offered = described.get("analyses")
    if not isinstance(offered, list) or not offered:
        return Tool(url, name, problems=(f"{name}: describes no analyses.",))
    analyses, problems = [], []
    for entry in offered:
        try:
            analyses.append(_analysis(url, entry))
        except KeyError as error:
            problems.append(f"{name}: {_id(entry)} has no {error}.")
        except (ValueError, TypeError, AttributeError) as error:
            problems.append(f"{name}: {_id(entry)} cannot be used: {error}")
    return Tool(url, name, tuple(analyses), tuple(problems))


def _id(entry) -> str:
    return str(entry.get("id", "an analysis")) if isinstance(entry, dict) else "an analysis"


def _analysis(url: str, entry: dict) -> Analysis:
    kinds = [*entry["inputs"].values(), entry["output_kind"]]
    unknown = [kind for kind in kinds if kind not in KINDS]
    if unknown:
        raise ValueError(f"the platform does not know the kind of data {', '.join(unknown)} (it knows {', '.join(KINDS)})")
    package, dot, rest = str(entry["id"]).partition(".")
    if not (dot and all(part.replace("_", "").isalnum() for part in (package, rest))):
        raise ValueError("an id has the form package.function, with letters, digits and _")
    return Analysis(
        id=entry["id"],
        category=entry["category"],
        package=entry["package"],
        function=entry["function"],
        description=entry["description"],
        runner=ToolRunner(url, entry["id"], needed=RESULT_FIELDS.get(entry["output_kind"], ())),
        inputs=dict(entry["inputs"]),
        output_kind=entry["output_kind"],
        parameters=tuple(
            Parameter(**{**p, "choices": tuple(Choice(c["value"], c["label"]) for c in p.get("choices", ()))})
            for p in entry.get("parameters", ())
        ),
    )
