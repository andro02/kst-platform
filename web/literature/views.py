"""The literature page: the newest publications on the followed topics, and the topics."""

from __future__ import annotations

from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from runs.views import api

from . import fetching
from .models import Fetch, Publication, Topic, Visit
from .sources import SOURCES

CHECK_AGAIN_AFTER = timedelta(minutes=10)


def _filtered(params):
    publications = Publication.objects.prefetch_related("topics")
    if params.get("topic"):
        publications = publications.filter(topics__id=params["topic"])
    if params.get("source"):
        publications = publications.filter(Q(source=params["source"]) | Q(also_in__icontains=params["source"]))
    if params.get("q"):
        text = params["q"]
        publications = publications.filter(Q(title__icontains=text) | Q(abstract__icontains=text)
                                           | Q(venue__icontains=text))
    return publications.distinct()


@login_required
def publications(request):
    visit = Visit.objects.filter(user=request.user).first()
    seen_before = visit.seen_at if visit else None
    found = _filtered(request.GET)
    if request.GET.get("new") and seen_before:
        found = found.filter(found_at__gt=seen_before)
    page = Paginator(found, 30).get_page(request.GET.get("page"))

    new_count = Publication.objects.filter(found_at__gt=seen_before).count() if seen_before else None
    Visit.objects.update_or_create(user=request.user, defaults={"seen_at": timezone.now()})

    last = Fetch.objects.first()
    last_round = list(Fetch.objects.filter(started_at__gte=last.started_at - timedelta(minutes=30))) if last else []
    query = request.GET.copy()
    query.pop("page", None)
    return render(request, "literature/publications.html", {
        "page": "literature",
        "publications": page,
        "query": query.urlencode(),
        "seen_before": seen_before,
        "new_count": new_count,
        "topics": Topic.objects.annotate(count=Count("publications")),
        "sources": SOURCES,
        "filters": request.GET,
        "last_checked": last.started_at if last else None,
        "errors": [f for f in last_round if f.error],
        "total": Publication.objects.count(),
    })


@login_required
@require_POST
def check(request):
    """Fetch now, unless someone just did."""
    last = Fetch.objects.first()
    if last and timezone.now() - last.started_at < CHECK_AGAIN_AFTER:
        messages.success(request, "The sources were checked a few minutes ago; showing what they gave.")
        return redirect("literature:publications")
    summary = fetching.update()
    if summary.errors:
        messages.error(request, "Some sources did not answer: " + "; ".join(summary.errors))
    messages.success(request, f"Checked the sources: {summary.new} new publications.")
    return redirect("literature:publications")


@login_required
@require_POST
def add_topic(request):
    name = request.POST.get("name", "").strip()
    query = request.POST.get("query", "").strip() or name
    if not name:
        messages.error(request, "Give the topic a name.")
    else:
        try:
            with transaction.atomic():
                Topic.objects.create(name=name[:100], query=query[:200])
            messages.success(request, f"Following “{name}”. Its publications come with the next check.")
        except IntegrityError:
            messages.error(request, f"“{name}” is already followed.")
    return redirect("literature:publications")


@login_required
@require_POST
def toggle_topic(request, topic_id: int):
    topic = get_object_or_404(Topic, pk=topic_id)
    topic.active = not topic.active
    topic.save(update_fields=["active"])
    messages.success(request, f"{'Following' if topic.active else 'Stopped following'} “{topic.name}”.")
    return redirect("literature:publications")


def as_dict(publication: Publication) -> dict:
    return {
        "title": publication.title,
        "authors": publication.authors,
        "venue": publication.venue,
        "published": publication.published.isoformat() if publication.published else None,
        "doi": publication.doi or None,
        "link": publication.link,
        "pdf": publication.pdf_url or None,
        "sources": publication.sources,
        "topics": [t.name for t in publication.topics.all()],
        "cited_by": publication.cited_by,
        "abstract": publication.abstract,
        "found_at": publication.found_at.isoformat(),
    }


@api("GET")
def api_publications(request):
    """GET /api/literature?topic=<name>&q=<text>&days=<n>&limit=<n>: the newest publications first."""
    found = _filtered({"q": request.GET.get("q")})
    if request.GET.get("topic"):
        found = found.filter(topics__name__iexact=request.GET["topic"])
    if request.GET.get("days"):
        found = found.filter(published__gte=timezone.now().date() - timedelta(days=int(request.GET["days"])))
    limit = min(int(request.GET.get("limit") or 20), 100)
    return JsonResponse({
        "topics": [{"name": t.name, "query": t.query, "active": t.active} for t in Topic.objects.all()],
        "publications": [as_dict(p) for p in found[:limit]],
    })
