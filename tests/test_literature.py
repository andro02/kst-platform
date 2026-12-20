"""Literature tracking: parsing the sources' answers, keeping papers once, the page and the API.

The sources are not called: their answers are recorded in tests/data/literature
in the formats OpenAlex and arXiv document, with made-up papers.
"""

from datetime import date, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from django.core.management import call_command
from django.utils import timezone

from literature import fetching, sources
from literature.models import Fetch, Publication, Topic, Visit
from literature.sources import Arxiv, OpenAlex, Paper, SourceError, normalise_doi, title_key

DATA = Path(__file__).parent / "data" / "literature"
TODAY = date(2026, 12, 20)


# --- the sources' answers --------------------------------------------------------------------


def test_openalex_answer():
    papers = OpenAlex().parse((DATA / "openalex.json").read_bytes())
    assert len(papers) == 2                                    # the work without a title is skipped
    first = papers[0]
    assert first.title == "Example paper: adaptive assessment with knowledge spaces"
    assert first.doi == "10.1234/example.kst.1"
    assert first.authors == ["Ana Example", "Boris Sample"]
    assert first.venue == "Journal of Example Psychology"
    assert first.published == date(2026, 11, 20)
    assert first.abstract == "We study knowledge spaces and knowledge states."   # rebuilt from the index
    assert first.url == "https://example.org/paper-1" and first.cited_by == 3
    second = papers[1]
    assert second.doi == "" and second.authors == [] and second.abstract == ""
    assert second.url == "https://openalex.org/W1000000002"


def test_openalex_request(settings):
    settings.OPENALEX_API_KEY = ""
    url = urlparse(OpenAlex().url("knowledge space theory", date(2026, 1, 1), 50))
    params = parse_qs(url.query)
    assert url.netloc == "api.openalex.org"
    assert params["search"] == ['"knowledge space theory"']
    assert params["filter"] == ["from_publication_date:2026-01-01"]
    assert params["sort"] == ["publication_date:desc"] and "api_key" not in params
    settings.OPENALEX_API_KEY = "k"
    assert parse_qs(urlparse(OpenAlex().url("x", date(2026, 1, 1), 500)).query)["per_page"] == ["100"]


def test_arxiv_answer():
    papers = Arxiv().parse((DATA / "arxiv.xml").read_bytes())
    first = papers[0]
    assert first.external_id == "http://arxiv.org/abs/2612.00001"           # without the version
    assert first.title == "Example paper: learning spaces from response data"
    assert first.abstract == "An example abstract over two lines."
    assert first.authors == ["Milica Example", "Stefan Sample"]
    assert first.doi == "10.5555/example.arxiv.1" and first.venue == "arXiv (stat.ME)"
    assert first.pdf_url == "http://arxiv.org/pdf/2612.00001v2" and first.published == date(2026, 12, 1)


def test_arxiv_request_and_errors():
    params = parse_qs(urlparse(Arxiv().url("item tree analysis", 30)).query)
    assert params["search_query"] == ['all:"item tree analysis"']
    assert params["sortBy"] == ["submittedDate"] and params["sortOrder"] == ["descending"]
    with pytest.raises(SourceError, match="incorrect id format"):
        Arxiv().parse((DATA / "arxiv-error.xml").read_bytes())
    with pytest.raises(SourceError):
        Arxiv().parse(b"<html>not a feed")
    with pytest.raises(SourceError):
        OpenAlex().parse(b'{"error": "x"}')


def test_arxiv_keeps_only_papers_since_the_date(monkeypatch):
    monkeypatch.setattr(sources, "_get", lambda url, timeout=30: (DATA / "arxiv.xml").read_bytes())
    monkeypatch.setattr(Arxiv, "pause", 0)
    papers = Arxiv().search("knowledge space theory", date(2025, 1, 1))
    assert "Example paper: an old one" not in [p.title for p in papers] and len(papers) == 2


def test_dois_and_titles_are_compared_loosely():
    assert normalise_doi("https://doi.org/10.1/ABC") == normalise_doi("doi:10.1/abc") == "10.1/abc"
    assert title_key("Knowledge  Spaces: a Review!") == title_key("knowledge spaces - a review")


# --- keeping papers -----------------------------------------------------------------------------


class FakeSource:
    def __init__(self, name, papers=None, error=None):
        self.name, self.label, self.papers, self.error, self.asked = name, name, papers or [], error, []

    def search(self, query, since, limit=50):
        self.asked.append((query, since))
        if self.error:
            raise SourceError(self.error)
        return self.papers


@pytest.fixture
def fake_sources(monkeypatch):
    found = {
        "openalex": FakeSource("openalex", OpenAlex().parse((DATA / "openalex.json").read_bytes())),
        "arxiv": FakeSource("arxiv", Arxiv().parse((DATA / "arxiv.xml").read_bytes())[:2]),
    }
    monkeypatch.setattr(fetching, "SOURCES", found)
    monkeypatch.setattr(sources, "SOURCES", found)
    return found


@pytest.mark.django_db
def test_topics_followed_from_the_start():
    assert "Knowledge space theory" in Topic.objects.values_list("name", flat=True)
    assert Topic.objects.filter(active=True).count() == 5


@pytest.mark.django_db
def test_the_same_paper_from_two_sources_is_kept_once(fake_sources):
    summary = fetching.update(topics=[Topic.objects.get(name="Knowledge space theory")], today=TODAY)
    assert summary.new == 3 and not summary.errors          # 2 from OpenAlex, 1 more from arXiv
    shared = Publication.objects.get(title="Example paper: adaptive assessment with knowledge spaces")
    assert shared.sources == ["openalex", "arxiv"]
    assert shared.pdf_url == "http://arxiv.org/pdf/2611.00002v1"     # filled in from arXiv

    again = fetching.update(topics=[Topic.objects.get(name="Item tree analysis")], today=TODAY)
    assert again.new == 0 and Publication.objects.count() == 3
    assert shared.topics.count() == 2


@pytest.mark.django_db
def test_each_fetch_looks_back_from_the_last_one(fake_sources):
    topic = Topic.objects.get(name="Knowledge space theory")
    fetching.update(topics=[topic], today=TODAY)
    assert fake_sources["openalex"].asked[0][1] == TODAY - timedelta(days=365)
    fetching.update(topics=[topic], today=TODAY)
    assert fake_sources["openalex"].asked[1][1] == timezone.now().date() - timedelta(days=fetching.OVERLAP_DAYS)


@pytest.mark.django_db
def test_a_source_that_fails_is_recorded_and_the_others_go_on(fake_sources):
    fake_sources["arxiv"].error = "export.arxiv.org cannot be reached"
    summary = fetching.update(topics=[Topic.objects.get(name="Q-matrix")], today=TODAY)
    assert summary.new == 2
    assert summary.errors == ["arxiv, Q-matrix: export.arxiv.org cannot be reached"]
    topic = Topic.objects.get(name="Q-matrix")
    fake_sources["arxiv"].error = None
    fetching.update(topics=[topic], today=TODAY)                  # a failed fetch does not move the date
    assert fake_sources["arxiv"].asked[-1][1] == TODAY - timedelta(days=365)


@pytest.mark.django_db
def test_the_command(fake_sources, capsys):
    call_command("fetch_literature", "--source", "openalex")
    out = capsys.readouterr().out
    assert "Cognitive diagnosis models: 2 found, 2 new" in out             # topics in alphabetical order
    assert "Knowledge space theory: 2 found, 0 new" in out and "2 new publications." in out
    assert Fetch.objects.filter(source="openalex").count() == 5 and not Fetch.objects.filter(source="arxiv")


# --- the page and the API -------------------------------------------------------------------------


@pytest.mark.django_db
def test_the_page_lists_new_publications_once(client, user, fake_sources):
    empty = client.get("/literature/").content.decode()
    assert "No publications yet" in empty and "Knowledge space theory" in empty
    Visit.objects.filter(user=user).update(seen_at=timezone.now() - timedelta(minutes=1))
    fetching.update(topics=[Topic.objects.get(name="Knowledge space theory")], today=TODAY)

    page = client.get("/literature/").content.decode()
    assert "3 new since your last visit" in page and page.count('class="new"') == 3
    assert "Example paper: adaptive assessment with knowledge spaces" in page
    assert 'href="https://doi.org/10.1234/example.kst.1"' in page
    assert "Ana Example, Boris Sample" in page and "Journal of Example Psychology" in page
    assert 'class="new"' not in client.get("/literature/").content.decode()     # seen now


@pytest.mark.django_db
def test_filters(client, fake_sources):
    fetching.update(topics=[Topic.objects.get(name="Knowledge space theory")], today=TODAY)
    only_arxiv = client.get("/literature/?source=arxiv").content.decode()
    assert "learning spaces from response data" in only_arxiv and "second method" not in only_arxiv
    words = client.get("/literature/?q=prerequisite").content.decode()
    assert "second method" in words and "learning spaces from" not in words
    other = Topic.objects.get(name="Q-matrix").pk
    assert "No publications match" in client.get(f"/literature/?topic={other}").content.decode()


@pytest.mark.django_db
def test_check_now_and_not_again_at_once(client, fake_sources):
    response = client.post("/literature/check", follow=True)
    assert "3 new publications" in response.content.decode()
    asked = len(fake_sources["openalex"].asked)
    again = client.post("/literature/check", follow=True)
    assert "a few minutes ago" in again.content.decode() and len(fake_sources["openalex"].asked) == asked


@pytest.mark.django_db
def test_errors_are_shown(client, fake_sources):
    fake_sources["arxiv"].error = "export.arxiv.org cannot be reached"
    page = client.post("/literature/check", follow=True).content.decode()
    assert "did not answer" in page and "cannot be reached" in page


@pytest.mark.django_db
def test_follow_and_stop_following_topics(client):
    client.post("/literature/topics", {"name": "Learning spaces", "query": ""})
    topic = Topic.objects.get(name="Learning spaces")
    assert topic.query == "Learning spaces" and topic.active
    assert "already followed" in client.post("/literature/topics", {"name": "Learning spaces"}, follow=True).content.decode()
    client.post(f"/literature/topics/{topic.pk}/toggle")
    assert not Topic.objects.get(pk=topic.pk).active


@pytest.mark.django_db
def test_literature_needs_a_sign_in(anonymous_client):
    assert anonymous_client.get("/literature/").status_code == 302
    assert anonymous_client.get("/api/literature").status_code == 401


@pytest.mark.django_db
def test_api_for_services(client, fake_sources):
    fetching.update(topics=[Topic.objects.get(name="Knowledge space theory")], today=TODAY)
    body = client.get("/api/literature?limit=1").json()
    assert len(body["publications"]) == 1 and len(body["topics"]) == 5
    first = body["publications"][0]
    assert first["title"] == "Example paper: learning spaces from response data"      # newest first
    assert first["link"] == "https://doi.org/10.5555/example.arxiv.1" and first["sources"] == ["arxiv"]
    by_topic = client.get("/api/literature?topic=knowledge space theory&days=36500").json()["publications"]
    assert len(by_topic) == 3
    words = client.get("/api/literature?q=prerequisite").json()["publications"]
    assert [p["title"] for p in words] == ["Example paper: a second method for prerequisite relations"]


@pytest.mark.django_db
def test_paper_dataclass_defaults():
    paper = Paper(source="x", external_id="1", title="T", published=None)
    assert paper.authors == [] and paper.doi == ""
