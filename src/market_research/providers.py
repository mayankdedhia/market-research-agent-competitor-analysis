"""Search request and response adapters. Transport is supplied by the caller."""

from dataclasses import dataclass
from time import perf_counter

from pydantic import HttpUrl, TypeAdapter, ValidationError

from .discovery import Hit, identity

URL = TypeAdapter(HttpUrl)


@dataclass(frozen=True)
class Adapter:
    endpoint: str
    excerpt_field: str
    limit_field: str | None

    def payload(self, query):
        options = (
            {self.limit_field: 10} if self.limit_field else {"index": {"id": "web"}}
        )
        return {"query": query, **options}

    def parse(self, payload):
        if not isinstance(payload, dict) or not isinstance(
            payload.get("results"), list
        ):
            raise ConnectionError("Invalid provider response")
        seen = set()
        rows = []
        for item in payload["results"]:
            if not isinstance(item, dict):
                continue
            try:
                url = URL.validate_python(item.get("url"))
            except ValidationError:
                continue
            if url.username or url.password or str(url) in seen:
                continue
            seen.add(str(url))
            excerpt = item.get(self.excerpt_field)
            highlights = item.get("highlights")
            if isinstance(highlights, list):
                highlights = " ".join(h for h in highlights if isinstance(h, str))
            if isinstance(highlights, str) and highlights.strip():
                excerpt = highlights
            title = item.get("title")
            rows.append(
                Page(
                    url,
                    title if isinstance(title, str) else "",
                    excerpt if isinstance(excerpt, str) else "",
                )
            )
        if payload["results"] and not rows:
            raise ConnectionError("No valid result URLs")
        return tuple(rows)


ADAPTERS = {
    "Tavily": Adapter("https://api.tavily.com/search", "content", "max_results"),
    "Context": Adapter("https://api.context.dev/v1/search", "description", None),
    "Exa": Adapter("https://api.exa.ai/search", "text", "numResults"),
}


@dataclass(frozen=True)
class Page:
    url: HttpUrl
    title: str
    excerpt: str


@dataclass(frozen=True)
class Measurement:
    provider: str
    query: str
    pages: tuple[Page, ...]
    domains: frozenset[str]
    elapsed_ms: float


class ProviderSearch:
    """Resolve only known references. Search prose never controls the shortlist."""

    def __init__(self, transport, references):
        self.transport = transport
        self.references = references
        self.measurements = []

    def __call__(self, provider, query):
        adapter = ADAPTERS[provider]
        start = perf_counter()
        pages = adapter.parse(self.transport(adapter.endpoint, adapter.payload(query)))
        hits = []
        for page in pages:
            subject = self.references.get(str(page.url))
            hits.append(
                Hit(subject, page.url) if subject else Hit(identity(str(page.url)))
            )
        self.measurements.append(
            Measurement(
                provider,
                query,
                pages,
                frozenset(hit.domain for hit in hits),
                (perf_counter() - start) * 1000,
            )
        )
        return tuple(hits)
