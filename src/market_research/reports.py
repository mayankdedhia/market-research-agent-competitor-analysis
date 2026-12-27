"""All names, numbers and events are hand-authored teaching fixtures."""

from hashlib import sha256
from typing import NamedTuple

from pydantic import BaseModel, ConfigDict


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

    @property
    def digest(self):
        return sha256(self.markdown.encode()).hexdigest()


def render(run_id, audience, version, action):
    lines = [
        "# Canvasport competitor brief",
        f"**Synthetic demonstration** · {audience} · Version {version} · 27 Dec 2026",
        "",
        "US creative project management software for teams reviewing client work. All companies, prices and events are fictional.",
        "",
        "## Key finding",
        "The three entry plans span USD 8 to 22 per user per month, billed annually. The lowest-priced option emphasizes guest reviews [1](#source-1), the middle tier emphasizes revisions [2](#source-2), and the highest-priced option emphasizes governance [3](#source-3).",
        "",
        "## Comparison",
        "| Rival | USD / user / month | Core features | Positioning | News in the last 90 days |",
        "| --- | ---: | --- | --- | --- |",
    ]
    for i, r in enumerate(RIVALS, 1):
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
    for i, r in enumerate(RIVALS, 1):
        lines += [
            f"### Source {i}",
            f"**{r.name}** · US product sheet and release log · 27 Dec 2026",
            "",
            f"USD {r.price} per user per month on an annual contract. {r.features} for {r.positioning.lower()}. {r.news}.",
            "",
        ]
    return Draft(
        run_id=run_id,
        audience=audience,
        version=version,
        action=action,
        markdown="\n".join(lines),
    )
