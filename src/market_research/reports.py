"""All names, numbers and events are hand-authored teaching fixtures."""

from datetime import date
from hashlib import sha256
from typing import NamedTuple

from pydantic import BaseModel, ConfigDict

from .discovery_sample import replay
from .observations import Observation


class Rival(NamedTuple):
    name: str
    price: int
    features: str
    positioning: str
    news: str


RIVALS = (
    Rival(
        "Kiteframe",
        8,
        "Kanban boards, guest reviews",
        "Small design studios",
        "Added guest annotations on 12 Dec 2026",
    ),
    Rival(
        "Loopnest",
        14,
        "Review queues, version history",
        "Distributed creative teams",
        "Released revision comparisons on 19 Nov 2026",
    ),
    Rival(
        "Proofharbor",
        22,
        "Audit logs, approval roles",
        "Regulated agencies",
        "Introduced approval policies on 4 Oct 2026",
    ),
)

DEFAULT_DOMAINS = tuple(r.name.lower() + ".example" for r in RIVALS)
SHEETS = dict(zip(DEFAULT_DOMAINS, RIVALS, strict=True))
SHEETS["inkpad.example"] = Rival(
    "Inkpad",
    10,
    "Review queues, comments",
    "Small agencies",
    "Added review reminders on 2 Dec 2026",
)

ACTIONS = {
    "Consultant": "Ask the client whether guest access or an audit trail matters more before recommending a shortlist.",
    "Executive": "Monitor whether entry-level offers start including approval controls before changing packaging.",
    "Analyst": "Use these offers as a first baseline. Recheck comparable tiers before inferring a trend.",
    "Founder": "Test whether small studios will pay for approval controls without a full agency suite.",
    "Social media agency": "Test two messages about guest feedback and sign-off speed. Compare demo bookings per landing page visit.",
}


class Draft(BaseModel):
    model_config = ConfigDict(frozen=True)
    run_id: str
    version: int
    audience: str
    action: str
    markdown: str
    domains: tuple[str, ...] = DEFAULT_DOMAINS

    @property
    def digest(self):
        return sha256(self.markdown.encode()).hexdigest()


def sample_prices(domains):
    shared = {"geography": "US", "metric": "price", "observed": date(2026, 12, 27)}
    yield Observation(
        entity="canvasport.example",
        role="target",
        raw_value=None,
        status="unknown",
        **shared,
    )
    for i, domain in enumerate(domains, 1):
        yield Observation(
            entity=domain,
            role="rival",
            raw_value=SHEETS[domain].price,
            status="verified",
            source_ids=(f"source-{i}",),
            currency="USD",
            unit="user/month",
            plan="entry",
            billing_period="annual",
            **shared,
        )


def render(run_id, audience, version, action, domains=None):
    shortlist = replay()
    selected = shortlist.choose(shortlist.selected if domains is None else domains)
    rivals = [SHEETS[domain] for domain in selected]
    prices = [
        o.raw_value
        for o in sample_prices(selected)
        if o.role == "rival" and o.status == "verified"
    ]
    finding = (
        f"The three entry plans span USD {min(prices)} to {max(prices)} per user per month, billed annually. "
        + " ".join(
            f"{r.name} offers {r.features.lower()} [{i}](#source-{i})."
            for i, r in enumerate(rivals, 1)
        )
    )
    lines = [
        "# Canvasport competitor brief",
        f"**Synthetic demonstration** · {audience} · Version {version} · 27 Dec 2026",
        "",
        "US creative project management software for teams reviewing client work. All companies, prices and events are fictional.",
        "",
        "## Key finding",
        finding,
        "",
        "## Comparison",
        "| Rival | USD / user / month | Core features | Positioning | News in the last 90 days |",
        "| --- | ---: | --- | --- | --- |",
    ]
    for i, r in enumerate(rivals, 1):
        cite = f"[{i}](#source-{i})"
        lines.append("| " + " | ".join(f"{item} {cite}" for item in r) + " |")
    lines += [
        "",
        "## Suggested next step",
        action,
        "",
        "## Evidence",
        "These fictional product records are the only sources. No live pages were consulted.",
        "",
    ]
    for i, r in enumerate(rivals, 1):
        lines += [
            f"### Source {i}",
            f"**{r.name}** · US product sheet and release log · 27 Dec 2026",
            "",
            f"USD {r.price} per user per month on an annual contract. {r.features} for {r.positioning.lower()}. {r.news}.",
            "",
        ]
    return Draft(
        run_id=run_id,
        domains=selected,
        audience=audience,
        version=version,
        action=action,
        markdown="\n".join(lines),
    )
