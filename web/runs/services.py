"""The glue between the database and the core: no HTTP here."""

from __future__ import annotations

import json
from dataclasses import asdict

from django.core.exceptions import ValidationError
from django.db import transaction

from ksplatform import DatasetError, KnowledgeStructure, PrerequisiteRelation, ResponseDataset, StructureError
from ksplatform.pipelines import PipelineError, PipelineStepError, next_options, run_pipeline, validate

from .models import Dataset, PipelineRun, StepRun


class InvalidUpload(ValueError):
    """The uploaded file is not data the platform can use."""


class InvalidPipeline(ValueError):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


def store_dataset(name: str, raw: bytes, filename: str = "", source: str = "upload") -> Dataset:
    """Check an uploaded file and store it.

    A .csv file is response data; a .json file is a relation (`items`, `pairs`)
    or a knowledge structure (`items`, `states`), e.g. exported from the graph.
    """
    try:
        if filename.lower().endswith(".csv") or not filename.lower().endswith(".json"):
            value = ResponseDataset.from_csv_bytes(raw, source_name=name)
            kind, size = Dataset.Kind.RESPONSES, value.n_respondents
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
        name=name or filename or "dataset",
        kind=kind,
        content=raw,
        content_hash=value.content_hash,
        items=list(value.items),
        size=size,
        source=source,
    )


def _datasets(data: dict) -> dict[str, Dataset]:
    """{input name: dataset id} -> {input name: Dataset}; unknown ids are pipeline problems."""
    if not isinstance(data, dict):
        raise InvalidPipeline(["'data' must map input names to dataset ids."])
    found, missing = {}, []
    for name, dataset_id in data.items():
        try:
            found[name] = Dataset.objects.get(pk=dataset_id)
        except (Dataset.DoesNotExist, ValidationError, ValueError, TypeError):  # bad UUIDs: ValidationError
            missing.append(f"Data input '{name}': no dataset with id {dataset_id!r}.")
    if missing:
        raise InvalidPipeline(missing)
    return found


def data_kinds(data: dict) -> dict[str, str]:
    return {name: dataset.kind for name, dataset in _datasets(data).items()}


def options(steps: list, data: dict) -> list[dict]:
    kinds = data_kinds(data)
    problems = validate({"steps": steps}, kinds) if steps else []
    if problems:
        raise InvalidPipeline(problems)
    return next_options(steps, kinds)


def check(spec: dict, data: dict) -> list[str]:
    return validate(spec, data_kinds(data))


def run(spec: dict, data: dict) -> PipelineRun:
    """Check and run a pipeline, and store it with every finished step.

    An invalid pipeline raises InvalidPipeline and stores nothing. A step that
    fails while running is stored as a failed run, with the steps before it.
    """
    datasets = _datasets(data)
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
            spec=spec, data=data_ids, status=status, error=error, failed_step=failed_step
        )
        for position, (step_id, analysis_run) in enumerate(finished.items()):
            StepRun.objects.create(pipeline=pipeline_run, position=position, step_id=step_id, **asdict(analysis_run))
    return pipeline_run
