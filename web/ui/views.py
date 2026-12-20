"""Pages for people: upload data, build a pipeline, read results.

The pages use the same services as the HTTP API; the pipeline builder calls
the API from the browser (options, check, run), so what the page offers is
exactly what the API allows.
"""

from __future__ import annotations

from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import select_template

from ksplatform import CATEGORIES, catalogue
from ksplatform.kinds import KINDS
from runs import services
from runs.models import Dataset, PipelineRun

from .diagrams import relation_diagram, state_label, structure_diagram

KIND_LABELS = {
    "responses": "Responses",
    "prerequisite_relation": "Prerequisite relation",
    "knowledge_structure": "Knowledge structure",
    "fit_measures": "Fit measures",
    "blim_fit": "BLIM fit",
    "assessment": "Assessment",
}

#: data input name the builder uses for each kind of dataset
DATA_INPUT_NAMES = {
    "responses": "responses",
    "prerequisite_relation": "relation",
    "knowledge_structure": "structure",
}


def builder(request):
    return render(request, "ui/builder.html", {
        "page": "builder",
        "builder_config": {
            "catalogue": catalogue(),
            "categories": CATEGORIES,
            "kinds": {kind: {"label": KIND_LABELS.get(kind, kind), "description": text} for kind, text in KINDS.items()},
            "data_input_names": DATA_INPUT_NAMES,
            "datasets": [d.summary() for d in Dataset.objects.all()],
        },
        "has_datasets": Dataset.objects.exists(),
    })


def datasets(request):
    error = None
    if request.method == "POST":
        upload = request.FILES.get("file")
        if upload is None:
            error = "Choose a file to upload."
        else:
            try:
                services.store_dataset(
                    name=request.POST.get("name", "").strip() or upload.name,
                    raw=upload.read(),
                    filename=upload.name,
                    source=request.POST.get("source", "").strip() or "upload",
                )
                return redirect("ui:datasets")
            except services.InvalidUpload as problem:
                error = f"{upload.name} could not be used: {problem}"
    return render(request, "ui/datasets.html", {
        "page": "datasets",
        "datasets": Dataset.objects.all(),
        "kind_labels": KIND_LABELS,
        "error": error,
    })


def runs(request):
    return render(request, "ui/runs.html", {"page": "runs", "runs": PipelineRun.objects.all()})


def _step_view(step, spec_step: dict, datasets: dict[str, Dataset], position: dict[str, int]) -> dict:
    """What the run page shows for one finished step."""
    inputs = []
    for name, source in spec_step["inputs"].items():
        if source.startswith("data."):
            dataset = datasets.get(source.removeprefix("data."))
            origin = f"data: {dataset.name}" if dataset else source
        else:
            origin = f"step {position[source]}"
        inputs.append({"name": name, "origin": origin, "hash": step.input_hashes.get(name, "")})

    result = step.result
    extra = {}
    if step.output_kind == "prerequisite_relation":
        extra["diagram"] = relation_diagram(result["items"], result["pairs"])
    elif step.output_kind == "knowledge_structure":
        extra["diagram"] = structure_diagram(result["items"], result["states"])
        extra["state_labels"] = [state_label(s, result["items"]) for s in result["states"]]
    elif step.output_kind == "assessment":
        counts: dict[str, int] = {}
        for respondent in result["respondents"]:
            label = state_label(respondent["state"], result["items"])
            counts[label] = counts.get(label, 0) + 1
        extra["state_counts"] = sorted(counts.items(), key=lambda kv: -kv[1])
        extra["respondents"] = [
            {**r, "label": state_label(r["state"], result["items"])} for r in result["respondents"][:200]
        ]
    elif step.output_kind == "blim_fit":
        extra["item_rows"] = [
            {"item": item, "beta": result["beta"][item], "eta": result["eta"][item]} for item in result["items"]
        ]

    template = select_template([f"ui/results/{step.output_kind}.html", "ui/results/_generic.html"])
    package_version = step.environment.get("packages", {}).get(step.package)
    environment = step.environment
    runtime = (f"R {environment['r_version']}" if "r_version" in environment
               else f"Python {environment.get('python_version', '?')}")
    return {
        "runtime": runtime,
        "number": position[step.step_id],
        "step": step,
        "kind_label": KIND_LABELS.get(step.output_kind, step.output_kind),
        "package_version": package_version,
        "inputs": inputs,
        "result_template": template.template.name,
        "extra": extra,
    }


def run_detail(request, run_id):
    pipeline_run = get_object_or_404(PipelineRun, pk=run_id)
    datasets = {name: Dataset.objects.filter(pk=dataset_id).first() for name, dataset_id in pipeline_run.data.items()}
    spec_steps = {s["id"]: s for s in pipeline_run.spec["steps"]}
    position = {s["id"]: i for i, s in enumerate(pipeline_run.spec["steps"], start=1)}
    finished = [_step_view(step, spec_steps[step.step_id], datasets, position) for step in pipeline_run.step_runs.all()]
    not_run = [
        {"number": position[s["id"]], "analysis": s["analysis"], "failed": s["id"] == pipeline_run.failed_step}
        for s in pipeline_run.spec["steps"]
        if s["id"] not in {f["step"].step_id for f in finished}
    ]
    return render(request, "ui/run.html", {
        "page": "runs",
        "run": pipeline_run,
        "datasets": {name: d for name, d in datasets.items() if d},
        "steps": finished,
        "not_run": not_run,
    })


def home(request):
    return redirect("ui:builder" if Dataset.objects.exists() else "ui:datasets")
