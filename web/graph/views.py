"""Pages over the knowledge graph: browse its structures, see where each came
from, compare them, use one as data, and send a run's step to the graph.

Every call to the graph is made by the platform's server (graph/client.py),
so the browser needs no access to the graph and no CORS settings.
"""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from runs import services
from runs.models import Dataset, PipelineRun, StepRun
from ui.diagrams import relation_diagram, structure_diagram

from . import client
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
        "usable": entry["kind"] in USABLE_KINDS,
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
    except GraphError as error:
        return _unavailable(request, error)
    found.sort(key=lambda s: (not s["usable"], s["kind"], s.get("test") or "", s["id"]))
    return render(request, "graph/structures.html", {
        "page": "graph",
        "structures": found,
        "kinds": KIND_LABELS,
        "tests": tests,
        "kind": kind,
        "test": test,
    })


def _drawing(content: dict) -> dict:
    kind = content["kind"]
    if kind == "prerequisite_relation":
        return {"diagram": relation_diagram(content["nodes"], content["pairs"])}
    if kind == "knowledge_space":
        return {"diagram": structure_diagram(content["items"], content["states"])}
    if kind == "q_matrix":
        return {"q_rows": list(zip(content["items"], content["cells"]))}
    return {}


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
    already = Dataset.objects.filter(owner=request.user, content_hash=entry.get("content_hash") or "-").first()
    return render(request, "graph/structure.html", {
        "page": "graph",
        "s": _summary(entry),
        "provenance": entry.get("provenance") or {},
        "content": content,
        "made_from": made_from,
        "candidates": candidates,
        "already": already,
        **_drawing(content),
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
    except GraphError as error:
        if error.status in (400, 404):
            messages.error(request, f"These cannot be compared: {error}")
            return redirect("graph:structure", structure_id=reference)
        return _unavailable(request, error)
    return render(request, "graph/compare.html", {
        "page": "graph",
        "result": result,
        "reference": names.get(reference, {"id": reference}),
        "rows": [{**r, "structure": names.get(r["candidate"], {"id": r["candidate"]})} for r in result["results"]],
    })


@login_required
@require_POST
def use(request, structure_id: str):
    """Store the structure's export as the user's data, then open the builder with it."""
    if not client.configured():
        return _unavailable(request)
    try:
        entry = client.structure(structure_id)
        raw = client.export(structure_id)
    except GraphError as error:
        messages.error(request, f"Could not get {structure_id} from the graph: {error}")
        return redirect("graph:structure", structure_id=structure_id)
    if entry["kind"] not in USABLE_KINDS:
        messages.error(request, "Only prerequisite relations and knowledge spaces can start a pipeline.")
        return redirect("graph:structure", structure_id=structure_id)
    existing = Dataset.objects.filter(owner=request.user, content_hash=entry.get("content_hash") or "-").first()
    if existing:
        return redirect(f"{reverse('ui:builder')}?data={existing.pk}")
    try:
        dataset = services.store_dataset(
            owner=request.user,
            name=entry.get("label") or structure_id,
            raw=raw,
            filename=f"{structure_id}.json",
            source=f"graph:{structure_id}",
        )
    except services.InvalidUpload as problem:
        messages.error(request, f"The platform cannot read {structure_id}: {problem}")
        return redirect("graph:structure", structure_id=structure_id)
    if dataset.content_hash != entry.get("content_hash", dataset.content_hash):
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
