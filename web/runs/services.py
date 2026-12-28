"""The glue between the database and the core: no HTTP here."""

from __future__ import annotations

import json
from dataclasses import asdict

from django.core.exceptions import ValidationError
from django.db import transaction

from ksplatform import (
    DatasetError,
    KnowledgeStructure,
    PrerequisiteRelation,
    StructureError,
    get_analysis,
    import_q_matrix,
    import_responses,
    is_q_matrix,
)
from ksplatform.pipelines import PipelineError, PipelineStepError, next_options, run_pipeline, validate

from .models import Dataset, PipelineRun, SavedPipeline, StepRun


MAX_UPLOAD_BYTES = 20 * 1024 * 1024


class InvalidUpload(ValueError):
    """The uploaded file is not data the platform can use."""


class InvalidPipeline(ValueError):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


def store_dataset(owner, name: str, raw: bytes, filename: str = "", source: str = "upload",
                  kind: str = "") -> Dataset:
    """Check an uploaded file and store it.

    A .json file is a relation (`items`, `pairs`) or a knowledge structure (`items`,
    `states`), e.g. exported from the graph. A CSV or an Excel file is a Q-matrix if its
    first column is headed "item" or `kind` says so; otherwise it is response data, with
    student names or codes in the first column if there are any.
    """
    if len(raw) > MAX_UPLOAD_BYTES:
        raise InvalidUpload(f"The file is larger than {MAX_UPLOAD_BYTES // 1024 // 1024} MB.")
    extra = {}
    try:
        if not filename.lower().endswith(".json") and (kind == Dataset.Kind.Q_MATRIX or (not kind and is_q_matrix(raw))):
            value, raw, notes = import_q_matrix(raw)
            kind, size, extra = Dataset.Kind.Q_MATRIX, len(value.competencies), {"notes": notes}
        elif not filename.lower().endswith(".json"):
            imported = import_responses(raw, source_name=name)
            value, raw = imported.dataset, imported.content
            kind, size = Dataset.Kind.RESPONSES, value.n_respondents
            extra = {"respondent_labels": imported.labels, "label_heading": imported.label_heading[:100],
                     "notes": imported.notes}
        else:
            payload = json.loads(raw.decode("utf-8"))
            if not isinstance(payload, dict) or "items" not in payload:
                raise InvalidUpload("A JSON file needs 'items' and either 'pairs' or 'states'.")
            if "states" in payload:
                value = KnowledgeStructure.from_payload(payload)
                kind, size = Dataset.Kind.KNOWLEDGE_STRUCTURE, len(value.states)
            elif "pairs" in payload:
                value = PrerequisiteRelation.from_payload(payload)
                kind, size = Dataset.Kind.PREREQUISITE_RELATION, len(value.pairs)
            else:
                raise InvalidUpload("A JSON file needs 'items' and either 'pairs' or 'states'.")
    except InvalidUpload:
        raise
    except (DatasetError, StructureError, UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        raise InvalidUpload(str(error)) from error

    return Dataset.objects.create(
        owner=owner,
        name=name or filename or "dataset",
        kind=kind,
        content=raw,
        content_hash=value.content_hash,
        items=list(value.items),
        size=size,
        source=source,
        **extra,
    )


def _datasets(owner, data: dict) -> dict[str, Dataset]:
    """{input name: dataset id} -> {input name: Dataset}; unknown ids are pipeline problems.

    Only the owner's datasets are found: someone else's id is as unknown as a wrong one.
    """
    if not isinstance(data, dict):
        raise InvalidPipeline(["'data' must map input names to dataset ids."])
    found, missing = {}, []
    for name, dataset_id in data.items():
        try:
            found[name] = Dataset.objects.get(pk=dataset_id, owner=owner)
        except (Dataset.DoesNotExist, ValidationError, ValueError, TypeError):  # bad UUIDs: ValidationError
            missing.append(f"Data input '{name}': no dataset with id {dataset_id!r}.")
    if missing:
        raise InvalidPipeline(missing)
    return found


def data_kinds(owner, data: dict) -> dict[str, str]:
    return {name: dataset.kind for name, dataset in _datasets(owner, data).items()}


def options(owner, steps: list, data: dict) -> list[dict]:
    kinds = data_kinds(owner, data)
    problems = validate({"steps": steps}, kinds) if steps else []
    if problems:
        raise InvalidPipeline(problems)
    return next_options(steps, kinds)


def check(owner, spec: dict, data: dict) -> list[str]:
    return validate(spec, data_kinds(owner, data))


def run(owner, spec: dict, data: dict) -> PipelineRun:
    """Check and run a pipeline, and store it with every finished step.

    An invalid pipeline raises InvalidPipeline and stores nothing. A step that
    fails while running is stored as a failed run, with the steps before it.
    """
    datasets = _datasets(owner, data)
    inputs = {name: dataset.to_input() for name, dataset in datasets.items()}
    data_ids = {name: str(dataset.pk) for name, dataset in datasets.items()}

    try:
        result = run_pipeline(spec, inputs)
        finished, status, error, failed_step = result.steps, PipelineRun.Status.SUCCEEDED, "", ""
    except PipelineError:
        raise InvalidPipeline(validate(spec, {n: v.kind for n, v in inputs.items()}))
    except PipelineStepError as failure:
        finished, status = failure.completed, PipelineRun.Status.FAILED
        error, failed_step = str(failure.error), failure.step_id

    with transaction.atomic():
        pipeline_run = PipelineRun.objects.create(
            owner=owner, spec=spec, data=data_ids, status=status, error=error, failed_step=failed_step
        )
        for position, (step_id, analysis_run) in enumerate(finished.items()):
            StepRun.objects.create(pipeline=pipeline_run, position=position, step_id=step_id, **asdict(analysis_run))
    return pipeline_run


def save_pipeline(owner, name: str, spec: dict) -> SavedPipeline:
    """Keep a pipeline's steps under a name; the same name replaces the earlier version.

    The steps are checked as far as they can be without data: every analysis,
    parameter and link between steps must be valid.
    """
    name = (name or "").strip()
    if not name:
        raise InvalidPipeline(["Give the pipeline a name."])
    steps = spec.get("steps") if isinstance(spec, dict) else None
    if not isinstance(steps, list) or not steps:
        raise InvalidPipeline(["The pipeline needs at least one step."])
    data_names = {source.removeprefix("data.") for step in steps if isinstance(step, dict)
                  for source in (step.get("inputs") or {}).values() if str(source).startswith("data.")}
    # check with the kinds the data inputs need; a data input's kind is read off the analysis using it
    kinds = {}
    for step in steps:
        try:
            analysis = get_analysis(step.get("analysis", ""))
        except (ValueError, AttributeError):
            continue
        for input_name, source in (step.get("inputs") or {}).items():
            if str(source).startswith("data.") and input_name in analysis.inputs:
                kinds.setdefault(source.removeprefix("data."), analysis.inputs[input_name])
    problems = validate({"steps": steps}, {name: kinds.get(name, "responses") for name in data_names})
    if problems:
        raise InvalidPipeline(problems)
    saved, _ = SavedPipeline.objects.update_or_create(owner=owner, name=name, defaults={"spec": {"steps": steps}})
    return saved
