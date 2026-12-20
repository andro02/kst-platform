"""Fetch new publications for every topic from every source and keep them once."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q

from .models import Fetch, Publication, Topic
from .sources import SOURCES, Paper, SourceError, title_key

OVERLAP_DAYS = 7      # look a week back from the last fetch: sources add papers with earlier dates


@dataclass
class Summary:
    fetches: list[Fetch] = field(default_factory=list)

    @property
    def new(self) -> int:
        return sum(f.new for f in self.fetches)

    @property
    def errors(self) -> list[str]:
        return [f"{f.source}, {f.topic.name}: {f.error}" for f in self.fetches if f.error]


def first_since(today: date) -> date:
    return today - timedelta(days=getattr(settings, "LITERATURE_FIRST_DAYS", 365))


def since_for(source: str, topic: Topic, today: date) -> date:
    last = Fetch.objects.filter(source=source, topic=topic, error="").first()
    return last.started_at.date() - timedelta(days=OVERLAP_DAYS) if last else first_since(today)


def _existing(paper: Paper) -> Publication | None:
    match = Q(source=paper.source, external_id=paper.external_id)
    if paper.doi:
        match |= Q(doi=paper.doi)
    key = title_key(paper.title)
    if len(key) >= 20:             # short titles ("Introduction") are not enough to call two papers the same
        match |= Q(title_key=key)
    return Publication.objects.filter(match).first()


@transaction.atomic
def keep(paper: Paper, topic: Topic) -> bool:
    """Store a paper under a topic; True if it was not known before."""
    found = _existing(paper)
    if found:
        found.topics.add(topic)
        changed = False
        if paper.source != found.source and paper.source not in found.also_in:
            found.also_in = [*found.also_in, paper.source]
            changed = True
        if paper.source == found.source and paper.cited_by is not None and paper.cited_by != found.cited_by:
            found.cited_by = paper.cited_by
            changed = True
        for attribute in ("doi", "abstract", "pdf_url", "venue"):     # fill what the first source lacked
            if not getattr(found, attribute) and getattr(paper, attribute):
                setattr(found, attribute, getattr(paper, attribute))
                changed = True
        if changed:
            found.save()
        return False
    publication = Publication.objects.create(
        source=paper.source, external_id=paper.external_id, doi=paper.doi, title=paper.title,
        title_key=title_key(paper.title), authors=paper.authors, venue=paper.venue[:300],
        published=paper.published, abstract=paper.abstract, url=paper.url[:500], pdf_url=paper.pdf_url[:500],
        cited_by=paper.cited_by,
    )
    publication.topics.add(topic)
    return True


def update(sources: list[str] | None = None, topics: list[Topic] | None = None,
           today: date | None = None, limit: int = 50) -> Summary:
    """Ask every source about every active topic; a source that fails is recorded and skipped."""
    today = today or date.today()
    summary = Summary()
    for topic in topics if topics is not None else Topic.objects.filter(active=True):
        for name in sources or list(SOURCES):
            source = SOURCES[name]
            since = since_for(name, topic, today)
            fetch = Fetch(source=name, topic=topic, since=since)
            try:
                papers = source.search(topic.query, since, limit)
                fetch.found = len(papers)
                fetch.new = sum(keep(paper, topic) for paper in papers)
            except SourceError as error:
                fetch.error = str(error)
            fetch.save()
            summary.fetches.append(fetch)
    return summary
