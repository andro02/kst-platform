"""What the platform stores: data the user brings, and every pipeline run.

The core (ksplatform) knows nothing about the database. These models keep its
inputs byte for byte and its results field for field, so a stored run can be
handed to the knowledge graph exactly as `AnalysisRun.to_dict()` gives it.
"""

import json
import secrets
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from ksplatform import KnowledgeStructure, PrerequisiteRelation, ResponseDataset, import_q_matrix


class Dataset(models.Model):
    """Data a pipeline can take: responses, a relation, a knowledge structure or a Q-matrix."""

    class Kind(models.TextChoices):
        RESPONSES = "responses"
        PREREQUISITE_RELATION = "prerequisite_relation"
        KNOWLEDGE_STRUCTURE = "knowledge_structure"
        Q_MATRIX = "q_matrix"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    #: who uploaded it; only they see it (rows from before accounts have none)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.CASCADE, related_name="datasets")
    name = models.CharField(max_length=200)
    kind = models.CharField(max_length=40, choices=Kind.choices)
    #: the data as a file: the uploaded bytes when they were already a plain CSV or JSON, otherwise
    #: a plain CSV made from them. The hash of responses is the hash of these bytes
    content = models.BinaryField()
    #: the platform's content hash (what runs record as their input hash)
    content_hash = models.CharField(max_length=64, db_index=True)
    items = models.JSONField()
    #: respondents, pairs, states or competencies, depending on the kind
    size = models.PositiveIntegerField()
    #: where it came from, e.g. "upload" or "knowledge graph"
    source = models.CharField(max_length=200, blank=True, default="upload")
    uploaded_at = models.DateTimeField(auto_now_add=True)
    #: names or codes of the students, one per row; shown to the owner on the pages and never
    #: part of `content`, the API or anything sent to another service
    respondent_labels = models.JSONField(default=list, blank=True)
    label_heading = models.CharField(max_length=100, blank=True, default="")
    #: how the uploaded file was read, when it was not already a plain CSV
    notes = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self) -> str:
        return f"{self.name} ({self.kind})"

    @property
    def extension(self) -> str:
        return ".csv" if self.kind in (self.Kind.RESPONSES, self.Kind.Q_MATRIX) else ".json"

    def to_input(self):
        """The core's input object for this dataset."""
        raw = bytes(self.content)
        if self.kind == self.Kind.RESPONSES:
            return ResponseDataset.from_csv_bytes(raw, source_name=self.name)
        if self.kind == self.Kind.Q_MATRIX:
            return import_q_matrix(raw)[0]
        payload = json.loads(raw.decode("utf-8"))
        if self.kind == self.Kind.PREREQUISITE_RELATION:
            return PrerequisiteRelation.from_payload(payload)
        return KnowledgeStructure.from_payload(payload)

    def summary(self) -> dict:
        return {
            "id": str(self.id),
            "name": self.name,
            "kind": self.kind,
            "content_hash": self.content_hash,
            "items": self.items,
            "size": self.size,
            "source": self.source,
            "uploaded_at": self.uploaded_at.isoformat(),
        }


class PipelineRun(models.Model):
    """One pipeline, as chosen by the user, and how its run went."""

    class Status(models.TextChoices):
        QUEUED = "queued"
        RUNNING = "running"
        SUCCEEDED = "succeeded"
        FAILED = "failed"

    UNFINISHED = (Status.QUEUED, Status.RUNNING)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.CASCADE, related_name="runs")
    spec = models.JSONField()
    #: data input name -> dataset id, e.g. {"responses": "<uuid>"}
    data = models.JSONField()
    status = models.CharField(max_length=20, choices=Status.choices)
    error = models.TextField(blank=True, default="")
    failed_step = models.CharField(max_length=100, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True)
    finished_at = models.DateTimeField(null=True)
    #: when the owner first saw that it had finished; a finished run without it is new to them
    seen_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status"])]
        permissions = [
            ("read_all", "Can read every person's runs and datasets (for services such as the knowledge graph)"),
        ]

    def __str__(self) -> str:
        steps = ", ".join(step["analysis"] for step in self.spec.get("steps", []))
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.status}: {steps}"

    def summary(self) -> dict:
        return {
            "id": str(self.id),
            "status": self.status,
            "created_at": self.created_at.isoformat(),
            "steps": [step["analysis"] for step in self.spec.get("steps", [])],
            "error": self.error or None,
            "failed_step": self.failed_step or None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
        }

    @property
    def unfinished(self) -> bool:
        return self.status in self.UNFINISHED

    def seconds(self) -> int | None:
        """How long it ran, or has been running."""
        return round(((self.finished_at or timezone.now()) - self.started_at).total_seconds()) if self.started_at else None

    def detail(self) -> dict:
        return {
            **self.summary(),
            "spec": self.spec,
            "data": self.data,
            "results": {step.step_id: step.run_dict() for step in self.step_runs.all()},
        }


class StepRun(models.Model):
    """One finished step: the core's AnalysisRun, field for field."""

    pipeline = models.ForeignKey(PipelineRun, related_name="step_runs", on_delete=models.CASCADE)
    position = models.PositiveIntegerField()
    step_id = models.CharField(max_length=100)
    analysis_id = models.CharField(max_length=100)
    package = models.CharField(max_length=100)
    function = models.CharField(max_length=100)
    output_kind = models.CharField(max_length=100)
    params = models.JSONField()
    input_hashes = models.JSONField()
    # kept as the core's ISO strings, so run_dict() gives back exactly what the core gave
    started_at = models.CharField(max_length=40)
    finished_at = models.CharField(max_length=40)
    environment = models.JSONField()
    result = models.JSONField()

    class Meta:
        ordering = ["pipeline", "position"]
        constraints = [models.UniqueConstraint(fields=["pipeline", "step_id"], name="unique_step_per_pipeline")]

    def __str__(self) -> str:
        return f"{self.step_id}: {self.analysis_id}"

    RUN_FIELDS = (
        "analysis_id", "package", "function", "output_kind", "params",
        "input_hashes", "started_at", "finished_at", "environment", "result",
    )

    def run_dict(self) -> dict:
        """The same dict as the core's AnalysisRun.to_dict()."""
        return {name: getattr(self, name) for name in self.RUN_FIELDS}


class SavedPipeline(models.Model):
    """A pipeline kept under a name, to open again or run on other data.

    Only the steps are kept; the data is chosen each time it is run, so the same
    pipeline can be run on several datasets.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_pipelines")
    name = models.CharField(max_length=200)
    spec = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["owner", "name"], name="unique_pipeline_name_per_owner")]

    def __str__(self) -> str:
        return self.name

    def data_inputs(self) -> list[str]:
        """The data inputs the steps read, e.g. ["responses"]."""
        names = {source.removeprefix("data.") for step in self.spec.get("steps", [])
                 for source in step.get("inputs", {}).values() if str(source).startswith("data.")}
        return sorted(names)

    def summary(self) -> dict:
        return {
            "id": str(self.id),
            "name": self.name,
            "steps": [step["analysis"] for step in self.spec.get("steps", [])],
            "data_inputs": self.data_inputs(),
            "updated_at": self.updated_at.isoformat(),
        }

    def detail(self) -> dict:
        return {**self.summary(), "spec": self.spec}


class ApiToken(models.Model):
    """A key for services that call the API without a browser (the knowledge graph, MCP).

    Sent as `Authorization: Token <key>`; it acts as its user.
    """

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="api_token")
    key = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"token of {self.user}"

    @classmethod
    def issue(cls, user) -> "ApiToken":
        """A new key for `user`, replacing the old one."""
        cls.objects.filter(user=user).delete()
        return cls.objects.create(user=user, key=secrets.token_hex(32))
