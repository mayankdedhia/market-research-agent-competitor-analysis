"""Offline ranking of resolved products. Raw search text cannot assign fit scores."""

from collections import defaultdict
from dataclasses import dataclass
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

from .intake import RunSpec

PROVIDERS = ("Tavily", "Context", "Exa")


def identity(value: str) -> str:
    value = value.strip().casefold()
    if "://" in value or "." in value and " " not in value:
        url = urlsplit(value if "://" in value else "//" + value)
        return (url.hostname or "").removeprefix("www.").rstrip(".")
    return value


class Fit(BaseModel):
    """Each reason refers to the product's verified official source."""

    model_config = ConfigDict(frozen=True, str_strip_whitespace=True, str_min_length=1)
    name: str
    aliases: tuple[str, ...] = ()
    official: HttpUrl
    substitution: int = Field(ge=0, le=4)
    product_reason: str
    buyer: int = Field(ge=0, le=3)
    buyer_reason: str
    geography: int = Field(ge=0, le=2)
    region_reason: str

    @property
    def domain(self):
        return identity(str(self.official))


@dataclass(frozen=True)
class Case:
    spec: RunSpec
    products: tuple[Fit, ...]
    target_aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class Hit:
    domain: str
    # Only independently verified third-party references belong here.
    independent: HttpUrl | None = None


@dataclass(frozen=True)
class Candidate:
    fit: Fit
    providers: tuple[str, ...]
    sources: tuple[str, ...]

    @property
    def score(self):
        return (
            self.fit.substitution
            + self.fit.buyer
            + self.fit.geography
            + int(len(self.sources) > 1)
        )


@dataclass(frozen=True)
class Shortlist:
    ranked: tuple[Candidate, ...]
    warnings: tuple[str, ...]
    review: str

    @property
    def selected(self):
        return () if self.review else tuple(c.fit.domain for c in self.ranked[:3])

    def choose(self, domains):
        choice = tuple(domains)
        eligible = {c.fit.domain for c in self.ranked}
        if len(choice) != 3 or len(set(choice)) != 3 or not eligible.issuperset(choice):
            raise ValueError("Choose three distinct qualifying domains.")
        return choice


def discover(case: Case, search, *, focus="product") -> Shortlist:
    """Replay one query across fixture providers. An outage differs from zero hits."""
    spec = case.spec
    if spec.questions:
        raise ValueError(spec.questions[0])
    query = f"{spec.target} alternatives for {spec.buyer} in {spec.geography} · {spec.market}"
    if focus == "buyer":
        query = f"For {spec.buyer} in {spec.geography}, alternatives to {spec.target} in {spec.market}"
    providers = defaultdict(set)
    references = defaultdict(set)
    warnings = []
    for provider in PROVIDERS:
        try:
            hits = search(provider, query)
        except (TimeoutError, ConnectionError):
            warnings.append(f"{provider} unavailable. Coverage reduced.")
            continue
        for hit in hits:
            domain = identity(hit.domain)
            providers[domain].add(provider)
            if hit.independent:
                host = identity(str(hit.independent))
                if host != domain and not host.endswith("." + domain):
                    references[domain].add(str(hit.independent))
    if len(warnings) == len(PROVIDERS):
        raise ValueError("No discovery provider available.")

    return rank(case, providers, references, warnings)


def rank(case: Case, providers, references, warnings=()) -> Shortlist:
    """Rank reviewed identities using only the domains in this search."""
    spec = case.spec
    blocked = {
        identity(x)
        for x in (
            spec.target,
            spec.website,
            *case.target_aliases,
            *spec.exclusions.split(","),
        )
        if x.strip()
    }
    ranked = []
    seen = set()
    for fit in case.products:
        domain = fit.domain
        if domain in seen:
            raise ValueError("Resolve duplicate product assessments before ranking.")
        seen.add(domain)
        names = {identity(n) for n in (fit.name, *fit.aliases)}
        if domain not in providers or domain in blocked or names & blocked:
            continue
        sources = (str(fit.official), *sorted(references.get(domain, ())))
        candidate = Candidate(fit, tuple(sorted(providers[domain])), sources)
        if fit.substitution >= 3 and candidate.score >= 7:
            ranked.append(candidate)
    ranked.sort(key=lambda c: (-c.score, c.fit.domain))
    review = ""
    if len(ranked) < 3:
        review = "Fewer than three qualifying rivals. Revise the scope or search again."
    elif len(ranked) > 3 and ranked[2].score == ranked[3].score:
        review = "Third and fourth place tie. Choose three rivals."
    return Shortlist(tuple(ranked), tuple(warnings), review)
