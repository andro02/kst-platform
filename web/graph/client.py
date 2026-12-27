"""The knowledge graph's HTTP API, as the platform's server uses it.

The graph is a separate service (the group's knowledge-graph-storage project,
`python -m api`). Its address is the setting KG_API_URL; without it the graph
pages say how to connect it and the rest of the platform works as before.
Only the standard library is used, so the platform gains no dependency.
"""

from __future__ import annotations

import json
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from django.conf import settings

# Structures the platform can use as data: their export is a relation or a knowledge structure.
USABLE_KINDS = {
    "prerequisite_relation": "prerequisite_relation",
    "knowledge_space": "knowledge_structure",
    "q_matrix": "q_matrix",
}
# Steps the graph can import (its POST /api/imports/platform-step).
IMPORTABLE_ANALYSES = {"daks.iita", "pks.ita", "kst.space"}

# For an analysis the graph does not take, the one that gives the same result and that it does take.
SAME_RESULT = {"learning_spaces.iita": "daks.iita", "daks.space": "kst.space", "learning_spaces.space": "kst.space"}

KIND_LABELS = {
    "prerequisite_relation": "Prerequisite relation",
    "knowledge_space": "Knowledge space",
    "q_matrix": "Q-matrix",
    "learning_progression": "Learning progression",
    "competency_mapping": "Competency mapping",
}


class GraphError(Exception):
    """The graph refused a request (status 4xx/5xx) or could not be reached (status None)."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


def configured() -> bool:
    return bool(getattr(settings, "KG_API_URL", ""))


def _url(path: str, query: dict | None = None) -> str:
    base = settings.KG_API_URL.rstrip("/")
    url = f"{base}/api/{path}"
    if query:
        url += "?" + urlencode({k: v for k, v in query.items() if v not in (None, "")}, doseq=True)
    return url


def _request(method: str, path: str, *, query: dict | None = None, body: dict | None = None,
             raw: bool = False, timeout: float = 10):
    if not configured():
        raise GraphError("The knowledge graph is not connected (set KG_API_URL).")
    data = json.dumps(body).encode() if body is not None else None
    request = Request(_url(path, query), data=data, method=method,
                      headers={"Accept": "application/json", "Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = response.read()
    except HTTPError as error:
        try:
            message = json.loads(error.read()).get("error") or error.reason
        except (ValueError, AttributeError):
            message = error.reason
        raise GraphError(str(message), error.code) from error
    except (URLError, TimeoutError, OSError) as error:
        reason = getattr(error, "reason", error)
        raise GraphError(f"The knowledge graph does not answer at {settings.KG_API_URL} ({reason}).") from error
    return payload if raw else json.loads(payload)


def structures(kind: str | None = None, test: str | None = None) -> list[dict]:
    return _request("GET", "structures", query={"kind": kind, "test": test})["structures"]


def structure(structure_id: str) -> dict:
    return _request("GET", f"structures/{quote(structure_id, safe='')}")


def content(structure_id: str) -> dict:
    return _request("GET", f"structures/{quote(structure_id, safe='')}/content")


def lineage(structure_id: str) -> dict:
    return _request("GET", f"structures/{quote(structure_id, safe='')}/lineage")


def export(structure_id: str, unknown: str = "") -> bytes:
    """The structure as a file the platform (and the R and Python packages) read unchanged.

    A Q-matrix with unknown cells is refused unless `unknown` says how to write them (NA)."""
    return _request("GET", f"structures/{quote(structure_id, safe='')}/export", query={"unknown": unknown}, raw=True)


def provenance_file(structure_id: str) -> bytes:
    """Where the structure came from, as a Turtle file (PROV-O)."""
    return _request("GET", f"structures/{quote(structure_id, safe='')}/provenance", raw=True)


def compare(reference: str, candidates: list[str]) -> dict:
    return _request("GET", "compare", query={"reference": reference, "candidate": candidates})


def tests() -> list[dict]:
    return _request("GET", "tests")["tests"]


def test(test_id: str) -> dict:
    """A test with the texts of its items."""
    return _request("GET", f"tests/{quote(test_id, safe='')}")


def scheme(scheme_id: str) -> dict:
    """A competency scheme with its competencies."""
    return _request("GET", f"schemes/{quote(scheme_id, safe='')}")


def counterparts(scheme_id: str) -> dict:
    """The scheme's competencies with what they match in other schemes, and how those are linked."""
    return _request("GET", f"schemes/{quote(scheme_id, safe='')}/counterparts")


def response_datasets(sha256: str) -> list[dict]:
    return _request("GET", "response-datasets", query={"sha256": sha256})["response_datasets"]


def import_step(run_id: str, step_id: str, structure_id: str, label: str = "",
                test_id: str = "", test_label: str = "", relation: str = "") -> dict:
    """Ask the graph to import one step of a run; the graph fetches the run from the platform."""
    body: dict = {"run": run_id, "step": step_id, "structure": {"id": structure_id}}
    if label:
        body["structure"]["label"] = label
    if relation:
        body["relation"] = relation
    if test_id:
        body["test"] = {"id": test_id, **({"label": test_label} if test_label else {})}
    return _request("POST", "imports/platform-step", body=body, timeout=120)
