"""Publications on knowledge space theory and related fields, fetched from open sources."""

from django.conf import settings
from django.db import models


class Topic(models.Model):
    """What to follow: a phrase searched in every source."""

    name = models.CharField(max_length=100, unique=True)
    query = models.CharField(max_length=200, help_text="Searched as a phrase, e.g. knowledge space theory")
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Publication(models.Model):
    """One paper. The same paper found in two sources (by DOI or title) is kept once."""

    source = models.CharField(max_length=20)               # where it was found first: openalex, arxiv
    external_id = models.CharField(max_length=200)         # the source's id or URL
    doi = models.CharField(max_length=200, blank=True, db_index=True)
    title = models.TextField()
    title_key = models.CharField(max_length=200, db_index=True)   # normalised title, to find duplicates
    authors = models.JSONField(default=list)
    venue = models.CharField(max_length=300, blank=True)
    published = models.DateField(null=True, db_index=True)
    abstract = models.TextField(blank=True)
    url = models.URLField(max_length=500, blank=True)
    pdf_url = models.URLField(max_length=500, blank=True)
    cited_by = models.PositiveIntegerField(null=True)
    found_at = models.DateTimeField(auto_now_add=True, db_index=True)
    topics = models.ManyToManyField(Topic, related_name="publications")
    also_in = models.JSONField(default=list)               # other sources that have it

    class Meta:
        ordering = ["-published", "-found_at"]
        constraints = [models.UniqueConstraint(fields=["source", "external_id"], name="unique_publication_per_source")]

    def __str__(self) -> str:
        return self.title

    @property
    def link(self) -> str:
        return f"https://doi.org/{self.doi}" if self.doi else self.url

    @property
    def sources(self) -> list[str]:
        return [self.source, *self.also_in]


class Fetch(models.Model):
    """One look at one source for one topic: when, how many, what went wrong."""

    source = models.CharField(max_length=20)
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name="fetches")
    started_at = models.DateTimeField(auto_now_add=True)
    since = models.DateField()
    found = models.PositiveIntegerField(default=0)
    new = models.PositiveIntegerField(default=0)
    error = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]


class Visit(models.Model):
    """When a person last looked at the literature page, to mark what is new for them."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="literature_visit")
    seen_at = models.DateTimeField()
