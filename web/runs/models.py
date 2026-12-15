"""What the platform stores: data the user brings, and every pipeline run.

The core (ksplatform) knows nothing about the database. These models keep its
inputs byte for byte and its results field for field, so a stored run can be
handed to the knowledge graph exactly as `AnalysisRun.to_dict()` gives it.
"""

import json
import uuid

from django.db import models

from ksplatform import KnowledgeStructure, PrerequisiteRelation, ResponseDataset


class Dataset(models.Model):
    """Data a pipeline can take: responses, a relation or a knowledge structure."""

    class Kind(models.TextChoices):
        RESPONSES = "responses"
        PREREQUISITE_RELATION = "prerequisite_relation"
        KNOWLEDGE_STRUCTURE = "knowledge_structure"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    kind = models.CharField(max_length=40, choices=Kind.choices)
    #: the file as uploaded, byte for byte: the hash of responses is the hash of these bytes
    content = models.BinaryField()
    #: the platform's content hash (what runs record as their input hash)
    content_hash = models.CharField(max_length=64, db_index=True)
    items = models.JSONField()
    #: respondents, pairs or states, depending on the kind
    size = models.PositiveIntegerField()
    #: where it came from, e.g. "upload" or "knowledge graph"
    source = models.CharField(max_length=200, blank=True, default="upload")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self) -> str:
        return f"{self.name} ({self.kind})"

    def to_input(self):
        """The core's input object for this dataset."""
        raw = bytes(self.content)
        if self.kind == self.Kind.RESPONSES:
            return ResponseDataset.from_csv_bytes(raw, source_name=self.name)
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
        SUCCEEDED = "succeeded"
        FAILED = "failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    spec = models.JSONField()
    #: data input name -> dataset id, e.g. {"responses": "<uuid>"}
    data = models.JSONField()
    status = models.CharField(max_length=20, choices=Status.choices)
    error = models.TextField(blank=True, default="")
    failed_step = models.CharField(max_length=100, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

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
        }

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
