"""Pages for people: upload data, build a pipeline, read results.

The pages use the same services as the HTTP API; the pipeline builder calls
the API from the browser (options, check, run), so what the page offers is
exactly what the API allows.
"""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import select_template
from django.views.decorators.http import require_POST

from ksplatform import CATEGORIES, catalogue
from ksplatform.kinds import KINDS
from runs import services
from runs.models import ApiToken, Dataset, PipelineRun, SavedPipeline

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


@login_required
def builder(request):
    datasets = Dataset.objects.filter(owner=request.user)
    saved = None
    if request.GET.get("saved"):
        saved = SavedPipeline.objects.filter(owner=request.user, pk=request.GET["saved"]).first()
    return render(request, "ui/builder.html", {
        "page": "builder",
        "builder_config": {
            "catalogue": catalogue(),
            "categories": CATEGORIES,
            "kinds": {kind: {"label": KIND_LABELS.get(kind, kind), "description": text} for kind, text in KINDS.items()},
            "data_input_names": DATA_INPUT_NAMES,
            "datasets": [d.summary() for d in datasets],
            "saved": saved.detail() if saved else None,
            "preselect": request.GET.get("data", ""),
        },
        "has_datasets": datasets.exists(),
        "saved": saved,
    })


@login_required
def datasets(request):
    error = None
    if request.method == "POST":
        upload = request.FILES.get("file")
        if upload is None:
            error = "Choose a file to upload."
        else:
            try:
                services.store_dataset(
                    owner=request.user,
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
        "datasets": Dataset.objects.filter(owner=request.user),
        "kind_labels": KIND_LABELS,
        "error": error,
    })


@login_required
def runs(request):
    return render(request, "ui/runs.html", {"page": "runs", "runs": PipelineRun.objects.filter(owner=request.user)})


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


@login_required
def run_detail(request, run_id):
    pipeline_run = get_object_or_404(PipelineRun, pk=run_id, owner=request.user)
    datasets = {name: Dataset.objects.filter(pk=dataset_id, owner=request.user).first()
                for name, dataset_id in pipeline_run.data.items()}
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


@login_required
def home(request):
    return redirect("ui:builder" if Dataset.objects.filter(owner=request.user).exists() else "ui:datasets")


def register(request):
    if request.user.is_authenticated:
        return redirect("ui:home")
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("ui:datasets")
    return render(request, "ui/register.html", {"form": form})


@login_required
def account(request):
    if request.method == "POST":
        token = ApiToken.issue(request.user)
        messages.success(request, "A new key was made. Copy it now: it is shown only once.")
        return render(request, "ui/account.html", {"page": "account", "new_key": token.key, "has_token": True})
    has_token = ApiToken.objects.filter(user=request.user).exists()
    return render(request, "ui/account.html", {"page": "account", "has_token": has_token})


@login_required
def saved_pipelines(request):
    return render(request, "ui/saved.html", {
        "page": "saved",
        "pipelines": SavedPipeline.objects.filter(owner=request.user),
    })


@login_required
@require_POST
def delete_saved_pipeline(request, pipeline_id):
    pipeline = get_object_or_404(SavedPipeline, pk=pipeline_id, owner=request.user)
    messages.success(request, f"Deleted the pipeline “{pipeline.name}”.")
    pipeline.delete()
    return redirect("ui:saved")


@login_required
@require_POST
def save_run_pipeline(request, run_id):
    pipeline_run = get_object_or_404(PipelineRun, pk=run_id, owner=request.user)
    try:
        saved = services.save_pipeline(request.user, request.POST.get("name", ""), pipeline_run.spec)
        messages.success(request, f"Saved as “{saved.name}”. Open it from Saved pipelines to run it on other data.")
    except services.InvalidPipeline as problem:
        messages.error(request, "Could not save: " + "; ".join(problem.problems))
    return redirect("ui:run", run_id=run_id)
