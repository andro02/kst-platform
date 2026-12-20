"""Where publications come from. Each source turns a phrase and a date into papers.

To follow another source, add a class with `name`, `label` and `search()` and
list it in SOURCES; nothing else changes. Parsing is kept apart from fetching
(`parse`), so it is tested on recorded answers.

  OpenAlex  https://api.openalex.org/works  (JSON; journals, conferences, books; a free
            key, setting OPENALEX_API_KEY, raises the daily allowance)
  arXiv     https://export.arxiv.org/api/query  (Atom XML; preprints; asks for 3 s between calls)
"""

from __future__ import annotations

import json
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings

USER_AGENT = "kst-platform literature tracker (https://github.com/andro02/kst-platform)"


class SourceError(Exception):
    """The source could not be reached or answered something unexpected."""


@dataclass
class Paper:
    source: str
    external_id: str
    title: str
    published: date | None
    authors: list[str] = field(default_factory=list)
    doi: str = ""
    venue: str = ""
    abstract: str = ""
    url: str = ""
    pdf_url: str = ""
    cited_by: int | None = None


def normalise_doi(value: str | None) -> str:
    """https://doi.org/10.1/ABC -> 10.1/abc"""
    if not value:
        return ""
    value = value.strip().lower()
    return re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", value)


def title_key(title: str) -> str:
    """Lower-case letters and digits only, to recognise the same title written differently."""
    return re.sub(r"[^a-z0-9]+", "", title.lower())[:200]


def _get(url: str, timeout: float = 30) -> bytes:
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.read()
    except HTTPError as error:
        raise SourceError(f"HTTP {error.code} from {url.split('?')[0]}") from error
    except (URLError, TimeoutError, OSError) as error:
        raise SourceError(f"{url.split('?')[0]} cannot be reached ({getattr(error, 'reason', error)})") from error


def _date(text: str | None) -> date | None:
    try:
        return date.fromisoformat(text[:10]) if text else None
    except ValueError:
        return None


class OpenAlex:
    name = "openalex"
    label = "OpenAlex"
    base = "https://api.openalex.org/works"
    fields = ("id,doi,display_name,publication_date,authorships,primary_location,"
              "abstract_inverted_index,cited_by_count")

    def url(self, query: str, since: date, limit: int) -> str:
        params = {
            "search": f'"{query}"',
            "filter": f"from_publication_date:{since.isoformat()}",
            "sort": "publication_date:desc",
            "per_page": min(limit, 100),
            "select": self.fields,
        }
        if getattr(settings, "OPENALEX_API_KEY", ""):
            params["api_key"] = settings.OPENALEX_API_KEY
        return f"{self.base}?{urlencode(params)}"

    def search(self, query: str, since: date, limit: int = 50) -> list[Paper]:
        return self.parse(_get(self.url(query, since, limit)))

    @staticmethod
    def abstract(index: dict | None) -> str:
        """OpenAlex gives abstracts as {word: [positions]}; put the words back in order."""
        if not index:
            return ""
        words = sorted((position, word) for word, positions in index.items() for position in positions)
        return " ".join(word for _, word in words)

    def parse(self, raw: bytes) -> list[Paper]:
        try:
            results = json.loads(raw)["results"]
        except (ValueError, KeyError, TypeError) as error:
            raise SourceError(f"OpenAlex answered something that is not a list of works ({error})") from error
        papers = []
        for work in results:
            title = (work.get("display_name") or work.get("title") or "").strip()
            if not title:
                continue
            location = work.get("primary_location") or {}
            source = location.get("source") or {}
            papers.append(Paper(
                source=self.name,
                external_id=work["id"],
                title=title,
                published=_date(work.get("publication_date")),
                authors=[a["author"]["display_name"] for a in work.get("authorships") or []
                         if (a.get("author") or {}).get("display_name")],
                doi=normalise_doi(work.get("doi")),
                venue=source.get("display_name") or "",
                abstract=self.abstract(work.get("abstract_inverted_index")),
                url=location.get("landing_page_url") or work["id"],
                pdf_url=location.get("pdf_url") or "",
                cited_by=work.get("cited_by_count"),
            ))
        return papers


ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV = "{http://arxiv.org/schemas/atom}"


class Arxiv:
    name = "arxiv"
    label = "arXiv"
    base = "https://export.arxiv.org/api/query"
    pause = 3.0          # seconds between calls, as arXiv asks
    _last_call = 0.0

    def url(self, query: str, limit: int) -> str:
        return f"{self.base}?" + urlencode({
            "search_query": f'all:"{query}"',
            "sortBy": "submittedDate",
            "sortOrder": "descending",
            "max_results": min(limit, 100),
        })

    def search(self, query: str, since: date, limit: int = 50) -> list[Paper]:
        wait = Arxiv._last_call + self.pause - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        try:
            raw = _get(self.url(query, limit))
        finally:
            Arxiv._last_call = time.monotonic()
        # arXiv has no date filter for this query form; the newest come first, so cut at `since`
        return [p for p in self.parse(raw) if p.published is None or p.published >= since]

    def parse(self, raw: bytes) -> list[Paper]:
        try:
            feed = ET.fromstring(raw)
        except ET.ParseError as error:
            raise SourceError(f"arXiv answered something that is not an Atom feed ({error})") from error
        papers = []
        for entry in feed.findall(f"{ATOM}entry"):
            entry_id = (entry.findtext(f"{ATOM}id") or "").strip()
            if "/api/errors" in entry_id:      # arXiv reports errors as an entry
                raise SourceError(f"arXiv: {(entry.findtext(f'{ATOM}summary') or '').strip()}")
            title = " ".join((entry.findtext(f"{ATOM}title") or "").split())
            if not entry_id or not title:
                continue
            pdf = next((link.get("href") for link in entry.findall(f"{ATOM}link") if link.get("title") == "pdf"), "")
            category = entry.find(f"{ARXIV}primary_category")
            papers.append(Paper(
                source=self.name,
                external_id=re.sub(r"v\d+$", "", entry_id),      # the same paper across versions
                title=title,
                published=_date(entry.findtext(f"{ATOM}published")),
                authors=[(a.findtext(f"{ATOM}name") or "").strip() for a in entry.findall(f"{ATOM}author")],
                doi=normalise_doi(entry.findtext(f"{ARXIV}doi")),
                venue=f"arXiv ({category.get('term')})" if category is not None else "arXiv",
                abstract=" ".join((entry.findtext(f"{ATOM}summary") or "").split()),
                url=entry_id,
                pdf_url=pdf,
            ))
        return papers


SOURCES = {source.name: source for source in (OpenAlex(), Arxiv())}
