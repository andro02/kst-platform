from django.db import models


class SentStep(models.Model):
    """A step the graph took, and the id it has there: shown on the run's page, and used
    to tell the graph which relation a knowledge space was built from."""

    step = models.OneToOneField("runs.StepRun", on_delete=models.CASCADE, related_name="in_graph")
    structure_id = models.CharField(max_length=200)
    sent_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"{self.step} -> {self.structure_id}"
