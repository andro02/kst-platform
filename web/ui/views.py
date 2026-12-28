"""Pages for people: upload data, build a pipeline, read results.

The pages use the same services as the HTTP API; the pipeline builder calls
the API from the browser (options, check, run), so what the page offers is
exactly what the API allows.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import select_template
from django.utils import timezone
from django.utils.http import content_disposition_header
from django.views.decorators.http import require_POST

from ksplatform import CATEGORIES, catalogue, tool_problems
from ksplatform.kinds import KINDS
from ksplatform.pipelines import repeated_steps
from runs import services
from runs.models import ApiToken, Dataset, PipelineRun, SavedPipeline

from .context import activity
from .diagrams import relation_diagram, state_label, structure_diagram

KIND_LABELS = {
    "responses": "Responses",
    "prerequisite_relation": "Prerequisite relation",
    "knowledge_structure": "Knowledge structure",
    "fit_measures": "Fit measures",
    "blim_fit": "BLIM fit",
    "assessment": "Assessment",
    "q_matrix": "Q-matrix",
    "skill_profiles": "Skill profiles",
}

#: a mastery probability between these says that the responses do not settle it
UNSURE = (0.2, 0.8)

#: data input name the builder uses for each kind of dataset
DATA_INPUT_NAMES = {
    "responses": "responses",
    "prerequisite_relation": "relation",
    "knowledge_structure": "structure",
    "q_matrix": "q_matrix",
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
        "tool_problems": tool_problems(),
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
                stored = services.store_dataset(
                    owner=request.user,
                    name=request.POST.get("name", "").strip() or upload.name,
                    raw=upload.read(),
                    filename=upload.name,
                    source=request.POST.get("source", "").strip() or "upload",
                    kind=request.POST.get("kind", ""),
                )
                messages.success(request, f"Stored “{stored.name}”. This is how it was read.")
                return redirect("ui:dataset", dataset_id=stored.pk)
            except services.InvalidUpload as problem:
                error = f"{upload.name} could not be used: {problem}"
    return render(request, "ui/datasets.html", {
        "page": "datasets",
        "datasets": Dataset.objects.filter(owner=request.user),
        "kind_labels": KIND_LABELS,
        "error": error,
    })


SHOWN_ROWS = 100


@login_required
def dataset_detail(request, dataset_id):
    """What a stored file holds."""
    dataset = get_object_or_404(Dataset, pk=dataset_id, owner=request.user)
    value, extra = dataset.to_input(), {}
    if dataset.kind == Dataset.Kind.RESPONSES:
        labels = dataset.respondent_labels
        extra["rows"] = [{"student": (labels[i] if labels else "") or i + 1, "values": row}
                         for i, row in enumerate(value.responses[:SHOWN_ROWS])]
        extra["solved"] = [(item, sum(column) / len(column))
                           for item, column in zip(value.items, zip(*value.responses))]
        extra["shown_rows"] = SHOWN_ROWS
    elif dataset.kind == Dataset.Kind.PREREQUISITE_RELATION:
        extra["diagram"] = relation_diagram(value.items, value.pairs)
    elif dataset.kind == Dataset.Kind.Q_MATRIX:
        extra["competencies"] = value.competencies
        extra["q_rows"] = list(zip(value.items, value.cells))
    else:
        extra["diagram"] = structure_diagram(value.items, value.states)
    return render(request, "ui/dataset.html", {
        "page": "datasets", "d": dataset, "kind_label": KIND_LABELS[dataset.kind], **extra,
    })


def _csv_file(name: str, rows) -> HttpResponse:
    """A CSV Excel opens with the right letters."""
    out = io.StringIO()
    csv.writer(out).writerows(rows)
    return HttpResponse("\ufeff" + out.getvalue(), content_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": content_disposition_header(True, name)})


@login_required
def dataset_file(request, dataset_id):
    """The stored file; with ?labels=1, responses with the students' names or codes put back."""
    dataset = get_object_or_404(Dataset, pk=dataset_id, owner=request.user)
    if request.GET.get("labels") and dataset.respondent_labels:
        value = dataset.to_input()
        return _csv_file(f"{dataset.name}.csv", [
            [dataset.label_heading or "student", *value.items],
            *([label, *row] for label, row in zip(dataset.respondent_labels, value.responses))])
    extension = dataset.extension
    return HttpResponse(bytes(dataset.content),
                        content_type="text/csv; charset=utf-8" if extension == ".csv" else "application/json",
                        headers={"Content-Disposition": content_disposition_header(
                            True, dataset.name.removesuffix(extension) + extension)})


@login_required
@require_POST
def remove_labels(request, dataset_id):
    dataset = get_object_or_404(Dataset, pk=dataset_id, owner=request.user)
    dataset.respondent_labels, dataset.label_heading, dataset.notes = [], "", []
    dataset.save(update_fields=["respondent_labels", "label_heading", "notes"])
    messages.success(request, "The student labels were deleted. Students are now shown by their row number.")
    return redirect("ui:dataset", dataset_id=dataset.pk)


@login_required
def runs(request):
    mine = PipelineRun.objects.filter(owner=request.user).prefetch_related("step_runs")
    shown = [{"run": run, "new": run.seen_at is None and not run.unfinished, "progress": _progress(run)} for run in mine]
    _mark_seen(mine)
    return render(request, "ui/runs.html", {"page": "runs", "runs": shown, "live": _live(s["progress"] for s in shown)})


def _progress(run) -> dict:
    return {"id": str(run.pk), "status": run.status, "done": len(run.step_runs.all()), "of": len(run.spec["steps"]),
            "steps": ", ".join(step["analysis"] for step in run.spec["steps"]), "unfinished": run.unfinished}


def _step_seconds(run) -> int:
    """How long the step that runs now has been running: since the one before it finished."""
    last = run.step_runs.last()
    since = datetime.fromisoformat(last.finished_at) if last else run.started_at
    return max(0, round((timezone.now() - since).total_seconds())) if since else 0


def _live(progress) -> str:
    """The state of the unfinished runs on a page; activity.js reloads the page when it changes."""
    return " ".join(f"{p['id']}:{p['status']}:{p['done']}" for p in progress if p["unfinished"])


def _mark_seen(runs) -> None:
    runs.filter(seen_at=None).exclude(status__in=PipelineRun.UNFINISHED).update(seen_at=timezone.now())


def run_activity(request):
    """What activity.js asks every few seconds while something runs."""
    if not request.user.is_authenticated:
        return JsonResponse({"active": 0, "new": 0, "runs": []}, status=401)
    mine = PipelineRun.objects.filter(owner=request.user).prefetch_related("step_runs")
    recent = [*mine.filter(status__in=PipelineRun.UNFINISHED),
              *mine.exclude(status__in=PipelineRun.UNFINISHED).filter(seen_at=None)[:10]]
    return JsonResponse({**activity(request.user), "runs": [_progress(run) for run in recent]})


def _student_names(step, spec_step: dict, datasets: dict[str, Dataset]) -> list:
    """The assessed students in order: their labels where the owner's file had them, else row numbers."""
    dataset = datasets.get(spec_step["inputs"].get("responses", "").removeprefix("data."))
    labels = dataset.respondent_labels if dataset else []
    count = len(step.result["respondents"])
    if len(labels) != count:
        labels = [""] * count
    return [label or number for number, label in enumerate(labels, start=1)]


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
            {**r, "student": student, "label": state_label(r["state"], result["items"])}
            for student, r in zip(_student_names(step, spec_step, datasets), result["respondents"][:200])
        ]
    elif step.output_kind == "skill_profiles":
        low, high = UNSURE
        extra["prevalence"] = [(c, result["prevalence"][c]) for c in result["competencies"]]
        extra["item_rows"] = [{"item": i, "guess": result["guess"][i], "slip": result["slip"][i]} for i in result["items"]]
        extra["respondents"] = [
            {"student": student, "skills": [
                {"probability": p, "answer": "unsure" if low < p < high else "yes" if p >= high else "no"}
                for p in r["probability"]]}
            for student, r in zip(_student_names(step, spec_step, datasets), result["respondents"][:200])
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


def _run_datasets(pipeline_run) -> dict:
    return {name: Dataset.objects.filter(pk=dataset_id, owner=pipeline_run.owner).first()
            for name, dataset_id in pipeline_run.data.items()}


@login_required
def students_file(request, run_id, step_id):
    """Every assessed student as a CSV, with their label: what they know and what comes next."""
    pipeline_run = get_object_or_404(PipelineRun, pk=run_id, owner=request.user)
    step = get_object_or_404(pipeline_run.step_runs, step_id=step_id)
    if step.output_kind not in ("assessment", "skill_profiles"):
        raise Http404("This step does not assess students.")
    spec_step = next(s for s in pipeline_run.spec["steps"] if s["id"] == step_id)
    names = _student_names(step, spec_step, _run_datasets(pipeline_run))
    if step.output_kind == "skill_profiles":
        return _csv_file(f"students-{step_id}.csv", [["student", *step.result["competencies"]], *(
            [name, *(round(p, 4) for p in r["probability"])] for name, r in zip(names, step.result["respondents"]))])
    items = step.result["items"]
    return _csv_file(f"students-{step_id}.csv", [["student", "knows", "probability", "ready to learn", "learned last"], *(
        [name, " ".join(i for i, knows in zip(items, r["state"]) if knows), r.get("probability", ""),
         " ".join(r["outer_fringe"]), " ".join(r["inner_fringe"])]
        for name, r in zip(names, step.result["respondents"]))])


@login_required
def run_detail(request, run_id):
    pipeline_run = get_object_or_404(PipelineRun, pk=run_id, owner=request.user)
    datasets = _run_datasets(pipeline_run)
    spec_steps = {s["id"]: s for s in pipeline_run.spec["steps"]}
    position = {s["id"]: i for i, s in enumerate(pipeline_run.spec["steps"], start=1)}
    _mark_seen(PipelineRun.objects.filter(pk=pipeline_run.pk))
    finished = [_step_view(step, spec_steps[step.step_id], datasets, position) for step in pipeline_run.step_runs.all()]
    not_run = [
        {"number": position[s["id"]], "analysis": s["analysis"], "failed": s["id"] == pipeline_run.failed_step}
        for s in pipeline_run.spec["steps"]
        if s["id"] not in {f["step"].step_id for f in finished}
    ]
    if pipeline_run.status == PipelineRun.Status.RUNNING and not_run:
        not_run[0]["running"] = True
    return render(request, "ui/run.html", {
        "page": "runs",
        "run": pipeline_run,
        "live": _live([_progress(pipeline_run)]),
        "step_seconds": _step_seconds(pipeline_run),
        "datasets": {name: d for name, d in datasets.items() if d},
        "steps": finished,
        "not_run": not_run,
        "warnings": repeated_steps(pipeline_run.spec),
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
