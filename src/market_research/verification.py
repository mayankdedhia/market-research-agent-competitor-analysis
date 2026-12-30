"""Local checks for custom comparisons. Keep disputed excerpts out of supported claims."""

import re
from collections import defaultdict
from decimal import Decimal

from .discovery import identity
from .evidence import CAPABILITY, KINDS, passages, select
from .vendor_prices import matches

FIELDS = ("Pricing", "Core features", "Positioning", "Recent news")

FEATURE = re.compile(
    r"\b(?:includes?|supports?|offers?|provides?|features|enables?|allows?|equipped with|"
    r"built-in|adjustable|automatic|customizable|wireless|rechargeable|"
    r"encrypts?|syncs?|exports?|imports?|tracks?|automates?|integrates? with)\s+[\w-]+"
    r"|\b\d+(?:\.\d+)?\s*(?:hours?|minutes?|modes?|levels?|settings?|mah|gb|tb|hz|watts?|°[cf])\b",
    re.IGNORECASE,
)
POSITION = re.compile(
    r"\b(?:(?:designed|built|made|ideal|intended|tailored|created|perfect|suitable) for|"
    r"helps?|designed to|lets?|empowers?|for (?:busy|small|growing|remote|professional))\s+[\w-]+",
    re.IGNORECASE,
)
VAGUE = re.compile(
    r"\b(?:may|might|could|rumou?red|coming soon|not yet|planned for|will soon|"
    r"best in class|amazing|world[- ]class|industry[- ]leading|unmatched|game[- ]changing|"
    r"great features|powerful features|innovative features)\b",
    re.IGNORECASE,
)
# Match only explicit, directly opposed capability statements, never absence of a mention.
POLARITY = re.compile(
    r"\b(?P<negative>does not |doesn't |no longer )?(?:supports?|includes?|offers?) "
    r"(?P<detail>[\w -]{3,80})[.!?]?$",
    re.IGNORECASE,
)


def grounded(field, row, pages, vendor, products=()):
    """Resolve the exact passage again before accepting a proposed citation."""
    for i, page in enumerate(pages):
        if page["url"] != row.get("url") or page["kind"] != KINDS[field]:
            continue
        source, reason = select(
            {"id": i, "passage": row.get("passage")}, pages, field, custom=True
        )
        if reason or source != row:
            continue
        text = row["quote"]
        if any(
            name != vendor.name
            and matches(name, text)
            and not matches(name, vendor.name)
            for name in products
        ):
            return False
        if field == "Recent news":
            return matches(vendor.name, text)
        domain = identity(page["url"])
        if not vendor.domain or (
            domain != vendor.domain and not domain.endswith("." + vendor.domain)
        ):
            return False
        if not matches(vendor.name, page["title"] + " " + page["text"]):
            return False
        if VAGUE.search(text) or len(text.split()) < 3:
            return False
        if field == "Core features":
            if re.search(
                r"\b(?:doesn't|no longer|not included|not compatible|does not)\b",
                text,
                re.IGNORECASE,
            ):
                return False
            return bool(CAPABILITY.search(text) or FEATURE.search(text))
        return bool(POSITION.search(text))
    return False


def opposing_passages(pages, vendor):
    for page in pages:
        if page["kind"] != "product":
            continue
        for i, text in enumerate(passages(page["text"])):
            m = POLARITY.search(text)
            if (
                m
                and m["negative"]
                and matches(vendor.name, text)
                and "instructions" not in text.casefold()
            ):
                yield (
                    m["detail"].casefold().strip(),
                    {
                        "quote": text,
                        "url": page["url"],
                        "title": page["title"],
                        "passage": i,
                        "provider": page["provider"],
                        "published": None,
                    },
                )


def check_selections(profile, vendor, pages, result, requested, products=()):
    negatives = profile["opposing"]
    if "Core features" in requested:
        negatives.update(opposing_passages(pages, vendor))
    for field in requested:
        for item in result.get(field, []):
            if not grounded(field, item, pages, vendor, products):
                profile["diagnostics"].append(
                    f"{field} · rejected · insufficient passage support"
                )
                continue
            rows = profile["support"].setdefault(field, [])
            if item not in rows:
                rows.append(item)
    for item in profile["support"].get("Core features", [])[:]:
        match = POLARITY.search(item["quote"])
        if match and (other := negatives.get(match["detail"].casefold().strip())):
            profile["support"]["Core features"].remove(item)
            disputed = profile["conflicts"].setdefault("Core features", [])
            for citation in (item, other):
                if citation not in disputed:
                    disputed.append(citation)


def reconcile_prices(profile, records):
    """Compare like terms. Keep different variants and commitments independent."""
    for row in records:
        if (
            not row["url"]
            or row["url"]
            != {
                "Official pricing page": profile["website"],
                "Amazon.in": profile.get("amazon_url"),
            }.get(row["provider"])
            or row["observed"] != profile.get("observed", row["observed"])
        ):
            continue
        if row["offers"][0].get("unavailable"):
            listed = profile.setdefault("unavailable_prices", [])
            if not any(
                r["url"] == row["url"]
                and r["offers"][0]["amount"] == row["offers"][0]["amount"]
                for r in listed
            ):
                listed.append(row)
            continue
        if row not in profile["prices"]:
            profile["prices"].append(row)
    groups = defaultdict(list)
    for row in profile["prices"]:
        rate = row["offers"][0]
        key = tuple(
            rate[k].casefold()
            for k in ("plan", "variant", "currency", "unit", "billing")
        )
        total = Decimal(rate["amount"]) * (12 if rate["period"] == "month" else 1)
        groups[(row["provider"], *key)].append((total, row))
    clean = []
    conflicts = []
    for entries in groups.values():
        rows = conflicts if len({value for value, _ in entries}) > 1 else clean
        rows.extend(row for _, row in entries)
    profile["support"].pop("Pricing", None)
    if clean:
        profile["support"]["Pricing"] = clean
    if conflicts:
        profile["conflicts"]["Pricing"] = conflicts


def summarize(profile):
    profile["evidence"] = {f: rows[0] for f, rows in profile["support"].items() if rows}
    status = {}
    for field in FIELDS:
        if (
            not profile["website"]
            and field != "Recent news"
            and not (field == "Pricing" and profile.get("amazon_url"))
        ):
            status[field] = "Skipped"
        elif profile["conflicts"].get(field):
            status[field] = "Conflict"
        elif field in profile["evidence"]:
            status[field] = "Supported"
        else:
            status[field] = "Missing"
    profile["status"] = status
    return tuple(f for f in FIELDS if status[f] in ("Missing", "Conflict"))
