"""HTTP API: a thin JSON layer over the core and the database.

Every endpoint answers JSON. Errors are {"error": "..."} or, for a pipeline
that cannot run, {"problems": ["...", ...]} with status 400.

  GET  /api/catalogue                         analyses grouped by step, with descriptions
  GET  /api/analyses/<id>                     one analysis: inputs, output, parameters
  GET  /api/datasets                          stored datasets
  POST /api/datasets                          upload: form field "file" (+ "name", "source")
  GET  /api/datasets/<id>                     one dataset
  GET  /api/datasets/<id>/content             the file as uploaded
  POST /api/pipelines/options                 {"steps": [...], "data": {...}} -> what can come next
  POST /api/pipelines/check                   {"spec": {...}, "data": {...}} -> problems
  GET  /api/runs                              stored pipeline runs
  POST /api/runs                              {"spec": {...}, "data": {...}} -> check, run, store
  GET  /api/runs/<id>                         one run with every step's result and provenance
  GET  /api/runs/<id>/steps/<step id>         one step as AnalysisRun.to_dict() (for the graph)

"data" maps the pipeline's data inputs to dataset ids: {"responses": "<id>"}.
"""

from __future__ import annotations

import json
from functools import wraps

from django.core.exceptions import ValidationError
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt

from ksplatform import catalogue as core_catalogue
from ksplatform import get_analysis

from . import services
from .models import Dataset, PipelineRun, StepRun


def _error(message: str, status: int = 400) -> JsonResponse:
    return JsonResponse({"error": message}, status=status)


def api(*methods: str):
    """JSON endpoint: allowed methods, CSRF off (no cookies are used), common errors."""

    def decorate(view):
        @csrf_exempt
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.method not in methods:
                return _error(f"Method {request.method} not allowed.", 405)
            try:
                return view(request, *args, **kwargs)
            except services.InvalidPipeline as error:
                return JsonResponse({"problems": error.problems}, status=400)
            except services.InvalidUpload as error:
                return _error(str(error))
            except (Dataset.DoesNotExist, PipelineRun.DoesNotExist, StepRun.DoesNotExist, ValidationError):
                return _error("Not found.", 404)

        return wrapper

    return decorate


def _body(request) -> dict:
    try:
        body = json.loads(request.body or b"{}")
    except json.JSONDecodeError as error:
        raise services.InvalidPipeline([f"The request body is not JSON: {error}"]) from error
    if not isinstance(body, dict):
        raise services.InvalidPipeline(["The request body must be a JSON object."])
    return body


@api("GET")
def catalogue(request):
    return JsonResponse({"categories": core_catalogue()})


@api("GET")
def analysis_detail(request, analysis_id):
    try:
        return JsonResponse(get_analysis(analysis_id).describe())
    except ValueError as error:
        return _error(str(error), 404)


@api("GET", "POST")
def datasets(request):
    if request.method == "GET":
        return JsonResponse({"datasets": [d.summary() for d in Dataset.objects.all()]})
    upload = request.FILES.get("file")
    if upload is None:
        return _error("Send the file in the form field 'file'.")
    dataset = services.store_dataset(
        name=request.POST.get("name", "") or upload.name,
        raw=upload.read(),
        filename=upload.name,
        source=request.POST.get("source", "") or "upload",
    )
    return JsonResponse(dataset.summary(), status=201)


@api("GET")
def dataset_detail(request, dataset_id):
    return JsonResponse(Dataset.objects.get(pk=dataset_id).summary())


@api("GET")
def dataset_content(request, dataset_id):
    dataset = Dataset.objects.get(pk=dataset_id)
    is_json = dataset.kind != Dataset.Kind.RESPONSES
    return HttpResponse(bytes(dataset.content), content_type="application/json" if is_json else "text/csv")


@api("POST")
def pipeline_options(request):
    body = _body(request)
    return JsonResponse({"options": services.options(body.get("steps") or [], body.get("data") or {})})


@api("POST")
def pipeline_check(request):
    body = _body(request)
    problems = services.check(body.get("spec") or {}, body.get("data") or {})
    return JsonResponse({"ok": not problems, "problems": problems})


@api("GET", "POST")
def runs(request):
    if request.method == "GET":
        return JsonResponse({"runs": [r.summary() for r in PipelineRun.objects.all()]})
    body = _body(request)
    pipeline_run = services.run(body.get("spec") or {}, body.get("data") or {})
    return JsonResponse(pipeline_run.detail(), status=201)


@api("GET")
def run_detail(request, run_id):
    return JsonResponse(PipelineRun.objects.get(pk=run_id).detail())


@api("GET")
def step_detail(request, run_id, step_id):
    return JsonResponse(StepRun.objects.get(pipeline_id=run_id, step_id=step_id).run_dict())
