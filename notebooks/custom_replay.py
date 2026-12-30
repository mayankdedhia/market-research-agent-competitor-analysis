"""Synthetic Phase 4.3 inputs for Notebook 09. Never called by live discovery."""

import json
from datetime import date

from pydantic import HttpUrl

from market_research.custom_collection import vendors_for
from market_research.evidence import validate
from market_research.intake import PlanDraft
from market_research.live_discovery import assessments, rank_matches
from market_research.providers import Page
from market_research.vendor_prices import price_records
from market_research.verification import check_selections, reconcile_prices, summarize

DAY = date(2026, 12, 30)


def discovery_review(kind):
    physical = kind == "Physical product"
    target = "Eylys Eye Massager" if physical else "Nimbus"
    scope = PlanDraft.propose(
        f"{target} in India",
        kind=kind,
        brand=target.split()[0],
        market="eye massagers" if physical else "workflow software",
        buyer="travellers" if physical else "design studios",
        title=f"Synthetic replay · {target} alternatives",
    ).spec
    names = ["Aster", "Beacon", "Cedar", "Delta"]
    pages = [
        Page(
            HttpUrl(f"https://guide.example/{n}"),
            n,
            f"{n} available in India for {scope.buyer}.",
        )
        for n in names
    ]
    raw = json.dumps(
        {
            "candidates": [
                {
                    "name": n,
                    "source": i + 1,
                    "quote": pages[i].excerpt,
                    "reason": f"Targets {scope.buyer} in India.",
                    "product": 4,
                    "buyer": 3,
                    "region": 2,
                }
                for i, n in enumerate(names)
            ]
        }
    )
    return rank_matches(scope, assessments(raw, "Exa", pages))


def replay_custom(kind, *, review=None):
    physical = kind == "Physical product"
    review = review or discovery_review(kind)
    scope = review.spec
    approved = review.approve(["Beacon", "Aster", "Delta"])
    urls = [
        f"https://{n}.example/pricing" for n in ("target", "beacon", "aster", "delta")
    ]
    profiles = {}
    for i, v in enumerate(vendors_for(approved, urls)):
        p = profiles[v.name] = {
            "name": v.name,
            "website": v.url,
            "observed": str(DAY),
            "support": {},
            "conflicts": {},
            "prices": [],
            "opposing": {},
            "diagnostics": [],
            "issues": [],
        }
        if physical:
            offer = {"@type": "Offer", "price": 2000 + i * 100, "priceCurrency": "INR"}
            product = {
                "@type": "Product",
                "name": v.name,
                "sku": "Graphite",
                "offers": offer,
            }
            html = f'<script type="application/ld+json">{json.dumps(product)}</script>'
        else:
            html = f"<title>{v.name}</title><article><h3>Studio</h3>INR {200 + i * 10} per seat per month billed annually</article>"
        reconcile_prices(p, price_records(v.name, kind, v.url, DAY, html))
        feature = (
            ("adjustable heat" if i != 2 else "wireless charging")
            if physical
            else ("custom reports" if i != 2 else "task tracking")
        )
        restriction = (
            "Charger sold separately." if physical else "Free plan limited to 5 users."
        )
        sources = [
            {
                "kind": "product",
                "text": f"{v.name} includes {feature}. Designed for {scope.buyer}. {v.name} · {restriction}",
                "url": f"https://{v.domain}/features",
                "provider": "Tavily",
                "published": None,
                "title": v.name,
            }
        ]
        picks = {
            "Core features": [{"id": 0, "passage": 0}],
            "Positioning": [{"id": 0, "passage": 1}],
        }
        if i < 3:
            sources.append(
                {
                    "kind": "news",
                    "text": f"{v.name} announced a new product edition.",
                    "title": v.name,
                    "url": f"https://news.example/{i}",
                    "provider": "Exa",
                    "published": f"2026-12-{20 + i}",
                }
            )
            picks["Recent news"] = [{"id": 1, "passage": 0}]
        selected = validate(picks, sources, list(picks), p["diagnostics"], custom=True)
        check_selections(p, v, sources, selected, picks)
        summarize(p)
    return approved, profiles
