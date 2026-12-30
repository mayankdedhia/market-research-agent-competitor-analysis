"""Offline intake. Only the confirmed RunSpec belongs in durable storage."""

import re
from dataclasses import dataclass, field, replace
from hashlib import sha256
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, HttpUrl, TypeAdapter, ValidationError

Chart = Literal[
    "Price bars",
    "Feature matrix",
    "Event timeline",
    "Market share",
    "Messaging matrix",
    "Positioning matrix",
    "Radar chart",
    "SWOT table",
    "Historical trend",
]
Display = Literal["Automatic", "Choose charts", "Tables only"]
Audience = Literal[
    "Executive", "Consultant", "Analyst", "Founder", "Social media agency"
]


class RunSpec(BaseModel):
    model_config = ConfigDict(frozen=True, str_strip_whitespace=True)
    target: str
    title: str
    market: str
    buyer: str
    geography: str
    audience: Audience = "Executive"
    objective: str
    focus: str = (
        "pricing, core features, key differentiators, limitations and target audience"
    )
    days: int = 90
    brand: str = ""
    kind: Literal["", "Physical product", "SaaS subscription"] = ""
    website: str = ""
    rivals: str = ""
    exclusions: str = ""
    stakeholders: tuple[Audience, ...] = ()
    instructions: str = ""
    baseline: str = ""
    display: Display = "Automatic"
    charts: tuple[Chart, ...] = ()
    spending_cap: Literal[0, 0.06, 0.08] = 0  # USD model reservation per request

    @property
    def is_sample(self):
        return self.target.casefold() == "canvasport"

    @property
    def statement(self):
        return (
            f"Identify {'three' if self.is_sample else 'up to three'} competitors of {self.target} in {self.market}.\n"
            f"Study {self.buyer} across {self.geography}.\n"
            f"Compare {self.focus} and cover news from the last {self.days} days.\n"
            f"Prepare a cited brief to {self.objective}.\n"
            f"Exclude {self.exclusions or 'none'}."
        )

    @property
    def questions(self):
        if not self.target:
            return ("Which company or product should we compare?",)
        if self.website:
            try:
                url = TypeAdapter(HttpUrl).validate_python(self.website)
                if url.username or url.password:
                    return ("Remove credentials from the website address.",)
            except ValidationError:
                return (
                    "Enter a full website address starting with https:// or http://.",
                )
        elif self.target.casefold() == "mercury":
            return (
                "Which Mercury do you mean? Enter its website or a more specific product name.",
            )
        issues = []
        for name in ("title", "market", "buyer", "geography", "objective", "focus"):
            if not getattr(self, name):
                issues.append(f"Enter a value for {name}.")
        if self.days < 1:
            issues.append("Choose a positive news period.")
        if self.audience in self.stakeholders:
            issues.append("Remove the primary reader from additional stakeholders.")
        if (self.display == "Choose charts") != bool(self.charts):
            issues.append(
                "Select at least one chart in Choose charts or clear chart choices."
            )
        excluded = {
            s.strip().casefold() for s in self.exclusions.split(",") if s.strip()
        }
        candidates = {s.strip().casefold() for s in self.rivals.split(",") if s.strip()}
        if (
            excluded & (candidates | {self.target.casefold()})
            or self.target.casefold() in candidates
        ):
            issues.append("Keep the target, rival candidates and exclusions distinct.")
        allowed = "3|three" if self.is_sample else "[1-3]|one|two|three"
        if re.search(
            rf"\b(?:find|compare|identify|include) (?!(?:{allowed})\b)(?:\d+|one|two|four|five) (?:rivals?|competitors?)\b|\b(?:no|without) citations\b",
            self.instructions,
            re.IGNORECASE,
        ):
            issues.append(
                "The sample requires three competitors and citations."
                if self.is_sample
                else "Choose one to three competitors and keep citations."
            )
        return tuple(issues)


def suggestions(target):
    market, buyer, geography = {
        "slack": ("workplace messaging", "business teams", "worldwide"),
        "canvasport": ("project management", "creative teams", "the US"),
    }.get(
        target.casefold(), ("the same product category", "similar buyers", "worldwide")
    )
    return {
        "title": f"{target} competitor brief".strip(),
        "market": market,
        "buyer": buyer,
        "geography": geography,
        "objective": "identify competitive strengths and gaps",
    }


def parse_query(query):
    head, *clauses = query.strip().split(",")
    values = {}
    # Keep legacy reader suffixes out of the product name and geography.
    head = re.sub(
        r" for (?:executives?|consultants?|analysts?|founders?|social media agenc(?:y|ies))$",
        "",
        head,
        flags=re.IGNORECASE,
    )
    parts = re.split(r"\s+in\s+", head, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 2:
        values["geography"] = parts[1].strip()
    values["target"] = re.sub(
        r"^(?:(?:search(?: for)?|find|identify)\s+)?competitors (?:of|for) |\bcompetitors$",
        "",
        parts[0],
        flags=re.IGNORECASE,
    ).strip()
    for clause in clauses:
        if m := re.fullmatch(r"last (\d+) days?", clause.strip(), re.IGNORECASE):
            values["days"] = int(m[1])
        elif m := re.fullmatch(r"exclude (.+)", clause.strip(), re.IGNORECASE):
            values["exclusions"] = ", ".join(
                filter(None, [values.get("exclusions"), m[1]])
            )
        else:
            values["instructions"] = (
                values.get("instructions", "") + " " + clause
            ).strip()
    return values


@dataclass(frozen=True)
class PlanDraft:
    spec: RunSpec
    query: str
    provided: frozenset[str]
    edited: frozenset[str] = frozenset()
    revision: int = 1
    session_id: str = field(default_factory=lambda: uuid4().hex)

    @classmethod
    def propose(cls, query="", **fields):
        values = parse_query(query) | fields
        defaults = suggestions(values["target"].strip())
        return cls(
            RunSpec(**(defaults | values)),
            query,
            frozenset(k for k, v in values.items() if v),
        )

    def origin(self, name):
        if name in self.edited:
            return "Edited"
        return "Provided" if name in self.provided else "Suggested"

    def edit(self, **changes):
        values = self.spec.model_dump()
        if not changes.keys() <= values.keys():
            raise ValueError("Unknown plan field.")
        if changes.get("display", self.spec.display) != "Choose charts":
            changes["charts"] = ()
        new = RunSpec(**(values | changes))
        if new.target != self.spec.target:
            new = new.model_copy(
                update={k: "" for k in ("brand", "kind", "website") if k not in changes}
            )
        edited = self.edited.union(k for k in changes if getattr(new, k) != values[k])
        defaults = suggestions(new.target)
        # Preserve accepted model suggestions through unrelated form edits.
        refresh = set(defaults) if new.target != self.spec.target else set()
        updates = {k: defaults[k] for k in refresh - edited - self.provided}
        return replace(
            self,
            spec=new.model_copy(update=updates),
            edited=edited,
            revision=self.revision + 1,
        )

    def statement_changes(self, text):
        """Parse only the displayed template. Never guess at a free-form rewrite."""
        pattern = (
            r"Identify (?:up to )?three competitors of (?P<target>.*?) in (?P<market>.*?)\.\s+"
            r"Study (?P<buyer>.*?) across (?P<geography>.*?)\.\s+"
            r"Compare (?P<focus>.*?) and cover news from the last (?P<days>\d+) days\.\s+"
            r"Prepare a cited brief to (?P<objective>.*?)\.\s+"
            r"Exclude (?P<exclusions>.*?)\."
        )
        match = re.fullmatch(pattern, text.strip())
        if not match:
            raise ValueError("Keep the sentence template, or edit fields instead.")
        values = match.groupdict()
        values["days"] = int(values["days"])
        if values["exclusions"] == "none":
            values["exclusions"] = ""
        return {k: v for k, v in values.items() if getattr(self.spec, k) != v}

    @property
    def confirmation(self):
        payload = f"{self.session_id}/{self.revision}/{self.spec.model_dump_json()}"
        return sha256(payload.encode()).hexdigest()

    def confirm(self, token):
        if token != self.confirmation:
            raise ValueError("Review the latest plan.")
        if self.spec.questions:
            raise ValueError(self.spec.questions[0])
        return self.spec
