"""Fictional Canvasport product records and price observations."""

from datetime import date, datetime
from typing import NamedTuple

from ..discovery_sample import replay
from ..intake import PlanDraft
from ..observations import Observation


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


def render(
    run_id, audience, version, action, domains=None, *, spec=None, baseline=None
):
    from .briefing import citation, compose

    spec = spec or PlanDraft.propose("Canvasport", audience=audience).spec
    shortlist = replay()
    selected = shortlist.choose(shortlist.selected if domains is None else domains)
    fits = {c.fit.domain: c.fit for c in shortlist.ranked}
    rows = []
    bibliography = []
    for i, d in enumerate(selected, 1):
        r = SHEETS[d]
        cite = citation(i, f"#source-{i}")
        when = "2026-12-27"
        event = datetime.strptime(r.news.split(" on ")[1], "%d %b %Y").date()
        recent = (date.fromisoformat(when) - event).days < spec.days
        rows.append(
            {
                "domain": d,
                "name": r.name,
                "observed": when,
                "why": f"{fits[d].product_reason} for {fits[d].buyer_reason.lower()} {cite}",
                "price": f"Entry · USD {r.price} per user per month, billed annually {cite}",
                "price_refs": cite,
                "offers": [
                    {
                        "region": "US",
                        "plan": "entry",
                        "currency": "USD",
                        "unit": "user",
                        "period": "month",
                        "billing": "annual",
                        "observed": when,
                        "amount": str(r.price),
                    }
                ],
                "features": r.features.split(", "),
                "feature_refs": cite,
                "feature": f"{r.features} {cite}",
                "position": f"{r.positioning} {cite}",
                "event_date": str(event) if recent else "",
                "event_refs": cite if recent else "",
                "news": f"{r.news} {cite}"
                if recent
                else "No verified news in this window.",
            }
        )
        bibliography.extend(
            [
                f"### Source {i}",
                f"**{r.name}** · Fictional US product sheet and release log · Published and retrieved {when}",
                f"USD {r.price} per user per month on an annual contract. {r.features} for {r.positioning.lower()}. {r.news}. {fits[d].product_reason} for {fits[d].buyer_reason.lower()}.",
            ]
        )
    return compose(
        run_id, spec, version, action, rows, [], bibliography, baseline, public=False
    )
