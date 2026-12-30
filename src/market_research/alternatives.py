"""Verify an alternative as a separate product before a user replaces a rival."""

import re
from datetime import UTC, datetime

import httpx
from bs4 import BeautifulSoup

from .custom_collection import Vendor
from .live_discovery import ApprovedShortlist, SavedRival, india_product
from .vendor_prices import (
    amazon_cards,
    amazon_price,
    amazon_search_url,
    amazon_url,
    matches,
    read_html,
)
from .verification import supplement_features


def eligible(approved, profiles):
    if not india_product(approved.spec):
        return []
    return [
        rival.name
        for rival in approved.rivals
        if rival.name in profiles
        and profiles[rival.name]["status"].get("Pricing") == "Missing"
        and len(rival.name.split()) >= 4
    ]


def candidates(approved, old, html):
    # Require the same brand and two-word category around a distinct model.
    words = old.split()
    brand, category = words[0], " ".join(words[-2:])
    pattern = re.compile(
        rf"^{re.escape(brand)} (?:[\w+-]+ ){{1,3}}{re.escape(category)}\b",
        re.IGNORECASE,
    )
    excluded = [x.strip() for x in approved.spec.exclusions.split(",") if x.strip()]
    seen = set()
    for asin, title in amazon_cards(html):
        match = pattern.match(title)
        if not match or asin in seen:
            continue
        name = match.group()
        if any(matches(x, name) for x in (*approved.product_names, *excluded)):
            continue
        seen.add(asin)
        yield name, amazon_url(f"https://www.amazon.in/dp/{asin}")
        if len(seen) == 2:
            break


def find_alternative(approved, profiles, old):
    if old not in eligible(approved, profiles):
        raise ValueError("Select a rival with missing pricing.")
    html = read_html(amazon_search_url(old))
    today = datetime.now(UTC).date()
    for name, url in candidates(approved, old, html):
        if any(p.get("amazon_url") == url for p in profiles.values()):
            continue
        try:
            detail = read_html(url)
            offer = amazon_price(name, url, today, detail)
        except (ValueError, OSError, httpx.HTTPError):
            continue
        soup = BeautifulSoup(detail, "html.parser")
        title = soup.select_one("#productTitle")
        if not title or not title.get_text(" ", strip=True).casefold().startswith(
            name.casefold()
        ):
            continue
        bullets = " | ".join(
            t.get_text(" ", strip=True) for t in soup.select("#feature-bullets li")
        )
        page = {
            "kind": "product",
            "provider": "Amazon.in",
            "url": url,
            "title": offer["title"],
            "text": bullets[:6400],
            "published": None,
        }
        profile = {
            "name": name,
            "website": "",
            "amazon_url": url,
            "observed": str(today),
            "support": {"Pricing": [offer]},
            "conflicts": {},
            "diagnostics": [],
            "status": {
                "Pricing": "Supported",
                "Core features": "Missing",
                "Positioning": "Skipped",
                "Recent news": "Skipped",
            },
            "selection": {
                "url": url,
                "title": offer["title"],
                "reason": f"Available same-brand alternative to {old}. Verified separately on Amazon.in.",
            },
        }
        supplement_features(profile, Vendor(name, url), [page], approved.product_names)
        if profile["support"].get("Core features"):
            profile["status"]["Core features"] = "Supported"
        return profile
    return None


def replace_rival(approved, profiles, old, replacement):
    """Preserve rival order and the other products' reviewed evidence."""
    name = replacement["name"]
    if old not in eligible(approved, profiles) or name in approved.product_names:
        raise ValueError("Review the current shortlist before replacing a rival.")
    new = SavedRival(name, replacement["selection"])
    rivals = tuple(new if r.name == old else r for r in approved.rivals)
    shortlist = ApprovedShortlist(approved.spec, rivals)
    rows = {
        n: replacement if n == name else profiles[n] for n in shortlist.product_names
    }
    return shortlist, rows
