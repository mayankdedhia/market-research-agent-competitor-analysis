"""Local checks for custom comparisons. Keep disputed excerpts out of supported claims."""

import re
from collections import defaultdict
from decimal import Decimal

from .discovery import identity
from .evidence import CAPABILITY, SOURCE_KINDS, audience_segments, passages, select
from .product_features import labels
from .vendor_prices import matches

FIELDS = ("Pricing", "Core features", "Positioning", "Recent news")

FEATURE = re.compile(
    r"\b(?:subtitles|video conferencing|screen sharing|meeting recordings?|live captions|file sharing|video meetings?|attendees per meeting|participants per meeting)\b|"
    r"\b(?:includes?|supports?|offers?|provides?|features|enables?|allows?|equipped with|"
    r"built-in|adjustable|automatic|customizable|wireless|rechargeable|"
    r"encrypts?|syncs?|exports?|imports?|tracks?|automates?|integrates? with)\s+[\w-]+"
    r"|\b\d+(?:\.\d+)?\s*(?:hours?|minutes?|modes?|levels?|settings?|mah|gb|tb|hz|watts?|°[cf])\b",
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


LIMIT = re.compile(
    r"\b(?:limited to \d+|maximum of \d+|up to \d+ (?:users|seats|members|projects|devices)|"
    r"does not (?:support|include|offer)|not compatible with|sold separately|"
    r"requires (?:an? )?(?:paid|separate|premium)|only available (?:on|with|to))\b",
    re.IGNORECASE,
)


def audience_evidence(text):
    if re.search(r"\b(?:not|never|unsuitable|excluding)\b", text, re.IGNORECASE):
        return False
    return (
        audience_segments(text)
        or re.search(
            r"\b(?:small and medium-sized businesses|collaborating teams|professional individuals)\b",
            text,
            re.IGNORECASE,
        )
        or re.search(
            r"\b(?:designed|built|made|ideal|intended|tailored|created|perfect|suitable) for (?!all\b|everyone\b|use\b|your\b)\w+",
            text,
            re.IGNORECASE,
        )
    )


def grounded(field, row, pages, vendor, products=()):
    """Resolve the exact passage again before accepting a proposed citation."""
    for i, page in enumerate(pages):
        if page["url"] != row.get("url") or page["kind"] != SOURCE_KINDS[field]:
            continue
        source, reason = select(
            {"id": i, "passage": row.get("passage")}, pages, field, custom=True
        )
        if reason or source != {k: v for k, v in row.items() if k != "feature"}:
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
        if field == "Limitations":
            return bool(
                (
                    matches(vendor.name, text)
                    or (
                        page["provider"]
                        in ("Confirmed product page", "Confirmed plan card")
                        and page["url"] == vendor.url
                    )
                )
                and LIMIT.search(text)
                and not VAGUE.search(text)
                and "?" not in text
            )
        physical_labels = labels(text) if field == "Core features" else ()
        if VAGUE.search(text) or (len(text.split()) < 3 and not physical_labels):
            return False
        if field == "Core features":
            if re.search(
                r"\b(?:doesn't|no longer|not included|not compatible|does not)\b",
                text,
                re.IGNORECASE,
            ):
                return False
            if (
                re.search(
                    r"\b(?:no|not|never|optional|sold separately)\b",
                    text,
                    re.IGNORECASE,
                )
                or "?" in text
            ):
                return False
            return bool(
                physical_labels or CAPABILITY.search(text) or FEATURE.search(text)
            )
        return bool(audience_evidence(text))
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


def supplement_features(profile, vendor, pages, products):
    """Cover missing categories from verified product detail pages only."""
    field = "Core features"
    rows = profile["support"].get(field, [])
    covered = {label for row in rows for label in labels(row["quote"])}
    added = 0
    for i, page in enumerate(pages):
        source = page["provider"]
        expected = {
            "Confirmed product page": profile.get("website", vendor.url),
            "Amazon.in": profile.get("amazon_url"),
        }
        if not expected.get(source) or page["url"] != expected[source]:
            continue
        for j, text in enumerate(passages(page["text"])):
            missing = set(labels(text)) - covered
            if not missing:
                continue
            row, reason = select({"id": i, "passage": j}, pages, field, custom=True)
            if reason or not grounded(field, row, pages, vendor, products):
                profile["diagnostics"].append(
                    f"Core features · {source} passage {j} rejected · {reason or 'insufficient product support'}"
                )
                continue
            profile["support"].setdefault(field, []).append(row)
            covered.update(missing)
            added += 1
    if added:
        profile["diagnostics"].append(
            f"Core features · {added} additional verified product passages"
        )


def supplement_limits(profile, vendor, pages, products):
    for i, page in enumerate(pages):
        if page["kind"] != "product":
            continue
        for j, text in enumerate(page.get("shown") or passages(page["text"])):
            if not LIMIT.search(text):
                continue
            item, reason = select(
                {"id": i, "passage": j}, pages, "Limitations", custom=True
            )
            if not reason and grounded("Limitations", item, pages, vendor, products):
                limits = profile["support"].setdefault("Limitations", [])
                if len(limits) < 3 and item not in limits:
                    limits.append(item)


def check_selections(profile, vendor, pages, result, requested, products=()):
    supplement_limits(profile, vendor, pages, products)
    # A confirmed plan card can establish a fact even if model selection fails.
    for i, page in enumerate(pages):
        if page.get("provider") not in (
            "Confirmed plan card",
            "Confirmed product overview",
            "Confirmed audience guide",
        ):
            continue
        for field in ("Core features", "Positioning"):
            if field not in requested or (
                page["provider"] == "Confirmed audience guide"
                and field != "Positioning"
            ):
                continue
            for j, text in enumerate(passages(page["text"])):
                if len(result.get(field, [])) >= 3:
                    continue
                detail = text.partition(" · ")[2] or text
                if (
                    field == "Core features"
                    and page["provider"] == "Confirmed product overview"
                    and not re.search(
                        r"\b(?:subtitles|live captions|screen sharing|file sharing|video conferencing|meeting recordings?)\b",
                        detail,
                        re.IGNORECASE,
                    )
                ):
                    continue
                if field == "Core features" and not (
                    CAPABILITY.search(detail) or FEATURE.search(detail)
                ):
                    continue
                if field == "Positioning" and not audience_evidence(
                    text if page["provider"] == "Confirmed audience guide" else detail
                ):
                    continue
                item, reason = select(
                    {"id": i, "passage": j}, pages, field, custom=True
                )
                if not reason and grounded(field, item, pages, vendor, products):
                    result.setdefault(field, []).append(item)
    negatives = profile["opposing"]
    if "Core features" in requested:
        negatives.update(opposing_passages(pages, vendor))
    for field in requested:
        for item in result.get(field, []):
            if not grounded(field, item, pages, vendor, products):
                profile["diagnostics"].append(
                    f"{field} · rejected · insufficient passage support · {item.get('provider')} passage {item.get('passage')}"
                )
                continue
            if "feature" in item:
                group = item["feature"]
                if group != "other" and group not in labels(item["quote"]):
                    profile["diagnostics"].append(
                        f"Core features · rejected unsupported grouping for passage {item['passage']}"
                    )
                    continue
            rows = profile["support"].setdefault(field, [])
            if not any(
                (r["url"], r["quote"]) == (item["url"], item["quote"]) for r in rows
            ):
                rows.append(item)
    if "Core features" in requested:
        supplement_features(profile, vendor, pages, products)
    for item in profile["support"].get("Core features", [])[:]:
        match = POLARITY.search(item["quote"])
        if match and (other := negatives.get(match["detail"].casefold().strip())):
            profile["support"]["Core features"].remove(item)
            disputed = profile["conflicts"].setdefault("Core features", [])
            for citation in (item, other):
                if citation not in disputed:
                    disputed.append(citation)

    if "Limitations" in profile["support"]:
        disputed = profile["conflicts"].get("Core features", [])
        profile["support"]["Limitations"] = [
            item for item in profile["support"]["Limitations"] if item not in disputed
        ]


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
