"""HTTP API: a thin JSON layer over the core and the database.

Every endpoint answers JSON. Errors are {"error": "..."} or, for a pipeline
that cannot run, {"problems": ["...", ...]} with status 400.

Who is asking: a browser signed in to the platform (session; changes also need
the CSRF token, sent as the X-CSRFToken header), or a service with a key
(`Authorization: Token <key>`, from the Account page). Everything except the
catalogue needs one of them (401 otherwise), and everyone sees only their own
datasets, runs and saved pipelines: someone else's id answers 404. A service
account with the permission runs.read_all (made with
`manage.py service_key`) can also read anyone's run, step and dataset by id:
the knowledge graph uses one to import a step that someone sent it.

  GET    /api/catalogue                         analyses grouped by step, with descriptions
  GET    /api/analyses/<id>                     one analysis: inputs, output, parameters
  GET    /api/datasets                          your datasets
  POST   /api/datasets                          upload: form field "file" (+ "name", "source", "kind")
  GET    /api/datasets/<id>                     one dataset
  GET    /api/datasets/<id>/content             the data as a file, without names or codes of students
  POST   /api/pipelines/options                 {"steps": [...], "data": {...}} -> what can come next
  POST   /api/pipelines/check                   {"spec": {...}, "data": {...}} -> problems, and warnings (steps that repeat)
  GET    /api/pipelines/saved                   your saved pipelines
  POST   /api/pipelines/saved                   {"name": "...", "spec": {...}} -> save (same name replaces)
  GET    /api/pipelines/saved/<id>              one saved pipeline with its steps
  DELETE /api/pipelines/saved/<id>              delete it
  GET    /api/runs                              your pipeline runs
  POST   /api/runs                              {"spec": {...}, "data": {...}} -> check, run, store (201);
                                                with "background": true -> check, queue (202), if there is a
                                                worker; ask for the run until "status" is not queued or running
  GET    /api/runs/<id>                         one run with every step's result and provenance
  GET    /api/runs/<id>/steps/<step id>         one step as AnalysisRun.to_dict() (for the graph)

"data" maps the pipeline's data inputs to dataset ids: {"responses": "<id>"}.
"""

from __future__ import annotations

import json
from functools import wraps

from django.conf import settings
from django.core.exceptions import ValidationError
from django.http import HttpResponse, JsonResponse
from django.middleware.csrf import CsrfViewMiddleware
from django.views.decorators.csrf import csrf_exempt

from ksplatform import catalogue as core_catalogue
from ksplatform import get_analysis, tool_problems
from ksplatform.pipelines import repeated_steps

from . import services
from .models import ApiToken, Dataset, PipelineRun, SavedPipeline, StepRun

NOT_FOUND = (Dataset.DoesNotExist, PipelineRun.DoesNotExist, StepRun.DoesNotExist,
             SavedPipeline.DoesNotExist, ValidationError)


def _error(message: str, status: int = 400) -> JsonResponse:
    return JsonResponse({"error": message}, status=status)


def _token_user(request):
    header = request.headers.get("Authorization", "")
    scheme, _, key = header.partition(" ")
    if scheme != "Token" or not key.strip():
        return None
    token = ApiToken.objects.select_related("user").filter(key=key.strip()).first()
    return token.user if token and token.user.is_active else None


_csrf = CsrfViewMiddleware(lambda request: None)


def api(*methods: str, public: bool = False):
    """JSON endpoint: allowed methods, who is asking, common errors.

    A request with a token is checked by its token and needs no CSRF token; a
    browser session must send the CSRF token for anything that changes data.
    """

    def decorate(view):
        @csrf_exempt
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.method not in methods:
                return _error(f"Method {request.method} not allowed.", 405)
            if "Authorization" in request.headers:
                user = _token_user(request)
                if user is None:
                    return _error("The token is not valid.", 401)
                request.user = user
            elif request.user.is_authenticated and request.method not in ("GET", "HEAD", "OPTIONS"):
                if _csrf.process_view(request, None, (), {}) is not None:
                    return _error("Missing or wrong CSRF token (send it in the X-CSRFToken header).", 403)
            if not public and not request.user.is_authenticated:
                return _error("Sign in, or send a token: Authorization: Token <key>.", 401)
            try:
                return view(request, *args, **kwargs)
            except services.InvalidPipeline as error:
                return JsonResponse({"problems": error.problems}, status=400)
            except services.InvalidUpload as error:
                return _error(str(error))
            except NOT_FOUND:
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


@api("GET", public=True)
def catalogue(request):
    return JsonResponse({"categories": core_catalogue(), "problems": tool_problems()})


@api("GET", public=True)
def analysis_detail(request, analysis_id):
    try:
        return JsonResponse(get_analysis(analysis_id).describe())
    except ValueError as error:
        return _error(str(error), 404)


@api("GET", "POST")
def datasets(request):
    if request.method == "GET":
        return JsonResponse({"datasets": [d.summary() for d in Dataset.objects.filter(owner=request.user)]})
    upload = request.FILES.get("file")
    if upload is None:
        return _error("Send the file in the form field 'file'.")
    dataset = services.store_dataset(
        owner=request.user,
        name=request.POST.get("name", "") or upload.name,
        raw=upload.read(),
        filename=upload.name,
        source=request.POST.get("source", "") or "upload",
        kind=request.POST.get("kind", ""),
    )
    return JsonResponse(dataset.summary(), status=201)


def _readable(model, user):
    """What `user` may read by id: their own rows, or every row for a service with runs.read_all."""
    if user.has_perm("runs.read_all"):
        return model.objects.all()
    return model.objects.filter(**({"pipeline__owner": user} if model is StepRun else {"owner": user}))


@api("GET")
def dataset_detail(request, dataset_id):
    return JsonResponse(_readable(Dataset, request.user).get(pk=dataset_id).summary())


@api("GET")
def dataset_content(request, dataset_id):
    dataset = _readable(Dataset, request.user).get(pk=dataset_id)
    is_json = dataset.extension == ".json"
    return HttpResponse(bytes(dataset.content), content_type="application/json" if is_json else "text/csv")


@api("POST")
def pipeline_options(request):
    body = _body(request)
    options = services.options(request.user, body.get("steps") or [], body.get("data") or {})
    return JsonResponse({"options": options})


@api("POST")
def pipeline_check(request):
    body = _body(request)
    problems = services.check(request.user, body.get("spec") or {}, body.get("data") or {})
    warnings = [] if problems else repeated_steps(body["spec"])
    return JsonResponse({"ok": not problems, "problems": problems, "warnings": warnings})


@api("GET", "POST")
def saved_pipelines(request):
    if request.method == "GET":
        saved = SavedPipeline.objects.filter(owner=request.user)
        return JsonResponse({"pipelines": [p.summary() for p in saved]})
    body = _body(request)
    saved = services.save_pipeline(request.user, body.get("name", ""), body.get("spec") or {})
    return JsonResponse(saved.detail(), status=201)


@api("GET", "DELETE")
def saved_pipeline_detail(request, pipeline_id):
    saved = SavedPipeline.objects.get(pk=pipeline_id, owner=request.user)
    if request.method == "DELETE":
        saved.delete()
        return JsonResponse({"deleted": str(pipeline_id)})
    return JsonResponse(saved.detail())


@api("GET", "POST")
def runs(request):
    if request.method == "GET":
        return JsonResponse({"runs": [r.summary() for r in PipelineRun.objects.filter(owner=request.user)]})
    body = _body(request)
    if body.get("background") and settings.RUNS_IN_BACKGROUND:
        queued = services.submit(request.user, body.get("spec") or {}, body.get("data") or {})
        return JsonResponse(queued.detail(), status=202)
    pipeline_run = services.run(request.user, body.get("spec") or {}, body.get("data") or {})
    return JsonResponse(pipeline_run.detail(), status=201)


@api("GET")
def run_detail(request, run_id):
    return JsonResponse(_readable(PipelineRun, request.user).get(pk=run_id).detail())


@api("GET")
def step_detail(request, run_id, step_id):
    step = _readable(StepRun, request.user).get(pipeline_id=run_id, step_id=step_id)
    return JsonResponse(step.run_dict())
