"""Pages over the knowledge graph: browse its structures, see where each came
from, compare them, use one as data, and send a run's step to the graph.

Every call to the graph is made by the platform's server (graph/client.py),
so the browser needs no access to the graph and no CORS settings.
"""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import content_disposition_header
from django.views.decorators.http import require_POST

from runs import services
from runs.models import Dataset, PipelineRun, StepRun
from ui.diagrams import relation_diagram, structure_diagram

from . import client, reading
from .client import IMPORTABLE_ANALYSES, KIND_LABELS, USABLE_KINDS, GraphError
from .models import SentStep

ACTIVITY_LABELS = {
    "data_driven": "derived from responses",
    "transformation": "built from another structure",
    "expert": "set by an expert",
    "query": "from QUERY answers",
    "import": "imported",
    "competency_alignment": "aligned by hand",
    "llm": "proposed by a language model",
}


def _unavailable(request, error: GraphError | None = None):
    return render(request, "graph/unavailable.html", {
        "page": "graph", "error": error, "connected": client.configured(),
    }, status=503 if client.configured() else 200)


def _summary(entry: dict) -> dict:
    """A structure as the list shows it."""
    return {
        **entry,
        "kind_label": KIND_LABELS.get(entry["kind"], entry["kind"]),
        "activity_label": ACTIVITY_LABELS.get(entry.get("activity") or "", entry.get("activity") or ""),
        "made_by": ", ".join(agent["name"] for agent in entry.get("agents", [])
                             if agent["id"] in entry.get("attributed_to", [])),
        # a structure over competencies has no test, so no responses it could be analysed with
        "usable": entry["kind"] in USABLE_KINDS and bool(entry.get("test")),
        "exportable": bool(entry.get("test")),
    }


def _texts(entry: dict) -> dict:
    """What the ids in a structure mean: {"items": {id: text}, "competencies": {id: label}}."""
    items = client.test(entry["test"])["items"] if entry.get("test") else []
    schemes = {entry.get(key) for key in ("scheme", "from_scheme", "to_scheme")} - {None}
    competencies = [c for scheme_id in sorted(schemes) for c in client.scheme(scheme_id)["competencies"]]
    return {
        "items": {i["id"]: i["text"] for i in items if i.get("text")},
        "competencies": {c["id"]: c["label"] for c in competencies if c.get("label") and c["label"] != c["id"]},
    }


@login_required
def structures(request):
    if not client.configured():
        return _unavailable(request)
    kind = request.GET.get("kind", "")
    test = request.GET.get("test", "")
    try:
        found = [_summary(s) for s in client.structures(kind=kind or None, test=test or None)]
        tests = client.tests()
        mapped = {s["from_scheme"]: s for s in client.structures(kind="competency_mapping") if s.get("from_scheme")}
    except GraphError as error:
        return _unavailable(request, error)
    test_labels = {t["id"]: t.get("label") for t in tests}
    for s in found:
        s["test_label"] = test_labels.get(s.get("test")) or s.get("test")
    found.sort(key=lambda s: (not s["usable"], s["kind"], s.get("test") or "", s["id"]))
    return render(request, "graph/structures.html", {
        "page": "graph",
        "structures": found,
        "kinds": KIND_LABELS,
        "mapped_schemes": sorted(mapped),
        "tests": tests,
        "kind": kind,
        "test": test,
    })


def _drawing(content: dict, texts: dict) -> dict:
    kind = content["kind"]
    if kind == "prerequisite_relation":
        return {"diagram": relation_diagram(content["nodes"], content["pairs"])}
    if kind == "knowledge_space":
        return {"diagram": structure_diagram(content["items"], content["states"])}
    if kind == "q_matrix":
        return {
            "q_rows": [(item, texts["items"].get(item, ""), cells)
                       for item, cells in zip(content["items"], content["cells"])],
            "q_columns": [(c, texts["competencies"].get(c, "")) for c in content["competencies"]],
            "unknown_cells": any(cell is None for cells in content["cells"] for cell in cells),
        }
    names = texts["competencies"]
    if content.get("links"):
        return {"links": [{
            "from": names.get(source, source), "to": names.get(target, target),
            "relation": reading.MATCHES.get(relation) or reading.in_words(relation), "status": link.get("status"),
        } for link in content["links"] for source, relation, target in [
            (link["from"], link["relation"], link["to"]) if "from" in link
            else (link["competency"], link["match"], link["counterpart"])]]}
    return {}


def _legend(content: dict, texts: dict) -> list[tuple[str, str]]:
    """The ids drawn in a diagram with their texts, when the graph has any."""
    if content["kind"] == "knowledge_space" or content.get("level") == "item":
        names, ids = texts["items"], content.get("items") or content.get("nodes")
    else:
        names, ids = texts["competencies"], content.get("nodes")
    return [(i, names[i]) for i in ids or [] if i in names]


def _candidates(entry: dict) -> list[dict]:
    """Structures that can be compared with this one: the same kind over the same test."""
    if not entry.get("test") and entry["kind"] != "q_matrix":
        return []
    same = client.structures(kind=entry["kind"], test=entry.get("test"))
    return [_summary(s) for s in same if s["id"] != entry["id"]]


@login_required
def structure(request, structure_id: str):
    if not client.configured():
        return _unavailable(request)
    try:
        entry = client.structure(structure_id)
        content = client.content(structure_id)
        lineage = client.lineage(structure_id)
        candidates = _candidates(entry)
        texts = _texts(entry)
    except GraphError as error:
        if error.status == 404:
            raise Http404(str(error)) from error
        return _unavailable(request, error)

    labels = {node["node"]: {**node, "label": node.get("label") or node["node"].split("/", 1)[-1]}
              for node in lineage.get("nodes", [])}
    made_from = [
        {"from": labels.get(edge["from"], {"label": edge["from"]}), "to": labels.get(edge["to"], {"label": edge["to"]}),
         "to_id": edge["to"].split("/", 1)[1] if edge["to"].startswith("structure/") else None}
        for edge in lineage.get("edges", [])
    ]
    already = _stored(request.user, entry)
    return render(request, "graph/structure.html", {
        "page": "graph",
        "s": _summary(entry),
        "provenance": entry.get("provenance") or {},
        "content": content,
        "made_from": made_from,
        "candidates": candidates,
        "already": already,
        "legend": _legend(content, texts),
        **_drawing(content, texts),
    })


def _stored(user, entry: dict) -> Dataset | None:
    """The user's copy of a structure: by its hash or, where the graph records none, by where it came from."""
    if entry.get("content_hash"):
        return Dataset.objects.filter(owner=user, content_hash=entry["content_hash"]).first()
    return Dataset.objects.filter(owner=user, source=f"graph:{entry['id']}").first()


def _file(name: str, raw: bytes, content_type: str) -> HttpResponse:
    return HttpResponse(raw, content_type=content_type, headers={
        "Content-Disposition": content_disposition_header(True, name), "X-Content-Type-Options": "nosniff"})


@login_required
def download(request, structure_id: str):
    """The structure as a file for the R and Python packages: a Q-matrix as CSV, the others as JSON."""
    if not client.configured():
        return _unavailable(request)
    try:
        if client.structure(structure_id)["kind"] == "q_matrix":
            cells = client.content(structure_id)["cells"]
            unknown = "NA" if any(cell is None for row in cells for cell in row) else ""
            return _file(f"{structure_id}.csv", client.export(structure_id, unknown=unknown), "text/csv; charset=utf-8")
        return _file(f"{structure_id}.json", client.export(structure_id), "application/json")
    except GraphError as error:
        return _refused(request, structure_id, error)


@login_required
def download_provenance(request, structure_id: str):
    if not client.configured():
        return _unavailable(request)
    try:
        return _file(f"{structure_id}.provenance.ttl", client.provenance_file(structure_id), "text/turtle; charset=utf-8")
    except GraphError as error:
        return _refused(request, structure_id, error)


def _refused(request, structure_id: str, error: GraphError):
    if error.status == 404:
        raise Http404(str(error)) from error
    if error.status is None or error.status >= 500:
        return _unavailable(request, error)
    messages.error(request, f"The graph cannot give this file: {error}")
    return redirect("graph:structure", structure_id=structure_id)


@login_required
def competencies(request, scheme_id: str):
    """The group's competencies, the standards they match, and what comes before and after those."""
    if not client.configured():
        return _unavailable(request)
    try:
        found = client.counterparts(scheme_id)
    except GraphError as error:
        if error.status == 404:
            raise Http404(str(error)) from error
        return _unavailable(request, error)
    own = {c["id"]: c.get("label") or c["id"] for c in found["competencies"]}
    for competency in found["competencies"]:
        for match in competency["counterparts"]:
            match["match_label"] = reading.MATCHES.get(match["match"]) or reading.in_words(match["match"])
            groups: dict[str, list] = {}
            for link in match["links"]:
                link["ours"] = [(i, own.get(i, i)) for i in link["mapped_from"]]
                groups.setdefault(reading.in_words(link["relation"]), []).append(link)
            match["groups"] = sorted(groups.items())
    return render(request, "graph/competencies.html", {
        "page": "graph", "scheme": found, "matched": sum(bool(c["counterparts"]) for c in found["competencies"]),
    })


@login_required
def compare(request):
    if not client.configured():
        return _unavailable(request)
    reference = request.GET.get("reference", "")
    candidates = request.GET.getlist("candidate")
    if not reference:
        return redirect("graph:structures")
    if not candidates:
        messages.error(request, "Choose at least one structure to compare with.")
        return redirect("graph:structure", structure_id=reference)
    try:
        result = client.compare(reference, candidates)
        names = {s["id"]: _summary(s) for s in client.structures(kind=result["kind"])}
        texts = _texts(names.get(reference, {}))
    except GraphError as error:
        if error.status in (400, 404):
            messages.error(request, f"These cannot be compared: {error}")
            return redirect("graph:structure", structure_id=reference)
        return _unavailable(request, error)
    kind = result["kind"]
    measures = reading.measures_of(kind, result["results"])
    return render(request, "graph/compare.html", {
        "page": "graph",
        "result": result,
        "reference": names.get(reference, {"id": reference}),
        "measures": measures,
        "rows": [{
            "candidate": r["candidate"],
            "structure": names.get(r["candidate"], {"id": r["candidate"]}),
            "values": [reading.show(r["measures"].get(m.key), m.form) for m in measures],
            "differences": reading.differences(kind, r["differences"], texts["items"], texts["competencies"]),
        } for r in result["results"]],
        "legend": sorted(texts["items"].items()) if kind != "q_matrix" else [],
    })


@login_required
@require_POST
def use(request, structure_id: str):
    """Store the structure's export as the user's data, then open the builder with it."""
    if not client.configured():
        return _unavailable(request)
    try:
        entry = client.structure(structure_id)
        raw = client.export(structure_id) if _summary(entry)["usable"] else b""
    except GraphError as error:
        messages.error(request, f"Could not get {structure_id} from the graph: {error}")
        return redirect("graph:structure", structure_id=structure_id)
    if not _summary(entry)["usable"]:
        messages.error(request, "Only relations, knowledge spaces and Q-matrices over a test's items can start a pipeline.")
        return redirect("graph:structure", structure_id=structure_id)
    existing = _stored(request.user, entry)
    if existing:
        return redirect(f"{reverse('ui:builder')}?data={existing.pk}")
    try:
        dataset = services.store_dataset(
            owner=request.user,
            name=entry.get("label") or structure_id,
            raw=raw,
            filename=f"{structure_id}.{'csv' if entry['kind'] == 'q_matrix' else 'json'}",
            kind="q_matrix" if entry["kind"] == "q_matrix" else "",
            source=f"graph:{structure_id}",
        )
    except services.InvalidUpload as problem:
        messages.error(request, f"The platform cannot read {structure_id}: {problem}")
        return redirect("graph:structure", structure_id=structure_id)
    if dataset.content_hash != (entry.get("content_hash") or dataset.content_hash):
        messages.error(request, "The export's hash differs from the one the graph records; check the graph.")
    return redirect(f"{reverse('ui:builder')}?data={dataset.pk}")


@login_required
def responses(request, dataset_id):
    """What the graph already knows about one of the user's response files, found by its hash."""
    dataset = get_object_or_404(Dataset, pk=dataset_id, owner=request.user, kind=Dataset.Kind.RESPONSES)
    if not client.configured():
        return _unavailable(request)
    try:
        known = client.response_datasets(dataset.content_hash)
        names = {s["id"]: _summary(s) for s in client.structures()} if known else {}
    except GraphError as error:
        return _unavailable(request, error)
    for entry in known:
        entry["found"] = [{**names.get(s["id"], {"id": s["id"]}), "derivation": s["derivation"]}
                          for s in entry["structures"]]
    return render(request, "graph/responses.html", {"page": "datasets", "dataset": dataset, "known": known})


@login_required
@require_POST
def send_step(request, run_id, step_id: str):
    """Ask the graph to import a step; the graph then reads the run from this platform."""
    pipeline_run = get_object_or_404(PipelineRun, pk=run_id, owner=request.user)
    step = get_object_or_404(StepRun, pipeline=pipeline_run, step_id=step_id)
    back = f"{reverse('ui:run', args=[run_id])}#step-{step_id}"
    if step.analysis_id not in IMPORTABLE_ANALYSES:
        messages.error(request, f"The graph does not take {step.analysis_id} results.")
        return redirect(back)
    structure_id = request.POST.get("structure_id", "").strip()
    if not structure_id:
        messages.error(request, "Give the structure an id for the graph.")
        return redirect(back)
    try:
        created = client.import_step(
            str(run_id), step_id, structure_id,
            label=request.POST.get("label", "").strip(),
            test_id=request.POST.get("test_id", "").strip(),
            test_label=request.POST.get("test_label", "").strip(),
            relation=request.POST.get("relation", "").strip(),
        )
    except GraphError as error:
        messages.error(request, f"The graph did not take step {step_id}: {error}")
        return redirect(back)
    SentStep.objects.update_or_create(step=step, defaults={"structure_id": created["id"]})
    url = reverse("graph:structure", args=[created["id"]])
    messages.success(request, f"Step {step_id} is in the graph as {created['id']}.")
    return redirect(url)
