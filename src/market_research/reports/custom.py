"""Build an audience-specific review from a frozen custom evidence snapshot."""

import re
from collections import defaultdict
from decimal import Decimal
from html import escape

from ..discovery import identity
from ..evidence import feature_names
from ..pricing import format_offer
from ..product_features import labels
from ..verification import FIELDS, audience_evidence
from .briefing import SOURCE_END, SOURCE_START, Draft, literal
from .profiles import comparisons, developments, matrix
from .public import Bibliography
from .views import EVENTS, FEATURES, MIN_TIMELINE_EVENTS, PRICE, View

ACTIONS = {
    "Executive": "Confirm the quoted terms and buyer fit before changing investment priorities.",
    "Analyst": "Recheck unresolved entries on the original pages and record the next observation date.",
    "Founder": "Interview buyers about a documented rival capability and test whether it changes their purchase decision.",
    "Consultant": "Agree on the client's required capabilities and validate comparable written quotes before recommending a vendor.",
    "Social media agency": "Test one cited use case with the intended audience and compare qualified responses.",
}


def snapshot(approved, profiles):
    """Persist only the reviewed evidence, selection reasons and field statuses."""
    names = approved.product_names
    if set(profiles) != set(names):
        raise ValueError("Collect evidence for the target and all approved rivals.")
    result = {}
    for i, name in enumerate(names):
        p = profiles[name]
        if p.get("name") != name or set(p.get("status", {})) != set(FIELDS):
            raise ValueError("Review the latest collection before creating a brief.")
        row = {
            k: p[k]
            for k in ("name", "website", "observed", "status", "support", "conflicts")
        }
        for field in ("unavailable_prices", "amazon_url", "diagnostics"):
            if p.get(field):
                row[field] = p[field]
        if i:
            row["selection"] = approved.rivals[i - 1].selection
        result[name] = row
    return result


def feature_label(text, name):
    """Use a short phrase from the passage, without guessing synonymous features."""
    phrase = re.sub(r"^" + re.escape(name) + r"\s+", "", text, flags=re.IGNORECASE)
    phrase = re.sub(
        r"^(?:includes?|offers?|features|supports?|provides?)\s+",
        "",
        phrase,
        flags=re.IGNORECASE,
    )
    phrase = phrase.strip(" .!").casefold()
    if 2 <= len(phrase) <= 40 and re.fullmatch(r"[\w ,+/-]+", phrase):
        return phrase
    return ""


def comparable_offers(rows):
    groups = defaultdict(list)
    for row in rows:
        for rate in row["offers"]:
            key = (
                row["observed"],
                rate["currency"],
                rate["unit"],
                rate["period"],
                rate["billing"],
                rate["plan"].casefold() if rate["period"] else "",
            )
            # Storefronts can list the same SKU under several sales channels.
            if not rate["period"] and any(
                name == row["name"]
                and other["variant"] == rate["variant"]
                and Decimal(other["amount"]) == Decimal(rate["amount"])
                for name, other in groups[key]
            ):
                continue
            groups[key].append((row["name"], rate))
    return {
        key: items
        for key, items in groups.items()
        if len({name for name, _ in items}) >= 2
    }


def pair_price(target, rival):
    groups = comparable_offers([target, rival])
    if len(groups) != 1:
        return None
    items = next(iter(groups.values()))
    if len(items) != 2:
        return None
    (_, base), (_, other) = items
    if Decimal(base["amount"]) == Decimal(other["amount"]):
        return None

    def quote(row, offer):
        text = format_offer(offer)
        if offer["variant"] != offer["plan"]:
            text += " · " + offer["variant"]
        return f"{row['name']} · {literal(text)} {offer['cite']}"

    return Decimal(other["amount"]) < Decimal(base["amount"]), (
        f"{quote(rival, other)} versus {quote(target, base)}."
    )


def comparison_row(row):
    def cell(field):
        content = " / ".join(row["claims"][field])
        if content and row["status"][field] == "Conflict":
            content += " · Other entries disputed"
        return content or row["status"][field]

    features = {literal(f): ref for f, ref in row["features"].items()}
    return {
        **row,
        "name": literal(row["name"]),
        "price": cell("Pricing"),
        "feature": cell("Core features"),
        "features": features,
        "feature_citations": features,
        "feature_refs": " ".join(dict.fromkeys(features.values())),
        "buyers": row["buyers"] or "Unverified",
        "event_date": bool(row["updates"]),
        "news": " / ".join(row["claims"]["Recent news"]),
    }


def price_summary(rows):
    for (day, currency, unit, period, billing, plan), items in comparable_offers(
        rows
    ).items():
        if not any(name == rows[0]["name"] for name, _ in items):
            continue
        amounts = [Decimal(o["amount"]) for _, o in items]
        low, high = min(amounts), max(amounts)
        terms = (
            f" per {period} on {literal(items[0][1]['plan'])} plans with {billing} billing"
            if period
            else " for a one-time purchase"
        )
        refs = " ".join(dict.fromkeys(o["cite"] for _, o in items))
        span = f"{low} to {high}" if low != high else str(low)
        return f"On {day}, prices across {len({n for n, _ in items})} products including {literal(rows[0]['name'])} were {currency} {span} per {unit}{terms}. {refs}"
    return "No matching price terms link the target to another product. Request comparable quotes before ranking costs."


def visuals(spec, rows):
    if spec.display == "Tables only":
        return [], []
    groups = comparable_offers(rows)
    events = {(day, row["name"], ref) for row in rows for day, ref in row["events"]}
    views = []
    omissions = []
    for kind in dict.fromkeys(spec.charts or (PRICE, FEATURES, EVENTS)):
        before = len(views)
        if kind == PRICE:
            for (day, currency, unit, period, billing, plan), items in groups.items():
                basis = f"{currency} per {unit}"
                if period:
                    basis += f" per {period} · {literal(items[0][1]['plan'])} · {billing} billing"
                else:
                    basis += " · One-time purchases"
                refs = " ".join(dict.fromkeys(o["cite"] for _, o in items))
                labels = tuple(
                    escape(
                        name
                        if period or name == o["variant"]
                        else f"{name} · {o['variant']}"
                    )
                    for name, o in items
                )
                views.append(
                    View(
                        kind=kind,
                        caption=f"{basis} · {day} {refs}",
                        price_axis=f"{currency} per {unit}"
                        + (f" per {period}" if period else ""),
                        labels=labels,
                        values=tuple(o["amount"] for _, o in items),
                    )
                )
        elif kind == FEATURES and any(r["features"] for r in rows):
            refs = " ".join(
                dict.fromkeys(c for r in rows for c in r["features"].values())
            )
            views.append(
                View(
                    kind=kind,
                    caption="Features grouped by cited evidence. ✓ means mentioned and ! means unconfirmed. "
                    + refs,
                    labels=tuple(escape(r["name"]) for r in rows),
                    values=tuple("|".join(r["features"]) for r in rows),
                )
            )
        elif kind == EVENTS and len(events) >= MIN_TIMELINE_EVENTS:
            points = sorted(events)
            refs = " ".join(dict.fromkeys(ref for _, _, ref in points))
            views.append(
                View(
                    kind=kind,
                    caption=f"{len(points)} dated reports in the review window. {refs}",
                    labels=tuple(escape(n) for _, n, _ in points),
                    values=tuple(day for day, _, _ in points),
                )
            )
        if before == len(views) and (spec.charts or kind == PRICE):
            reason = {
                PRICE: "Fewer than two products have comparable offers.",
                FEATURES: "No supported feature labels.",
                EVENTS: f"At least {MIN_TIMELINE_EVENTS} dated reports are required.",
            }.get(kind, "No supported series for this comparison.")
            omissions.append(f"{kind} skipped. {reason}")
    return views, omissions


def implication(reader, rows):
    rivals = rows[1:]
    if reader == "Analyst":
        count = sum(len(r["offers"]) for r in rows)
        gaps = sum(s != "Supported" for r in rows for s in r["status"].values())
        return f"Supported offers total {count}. Fields requiring follow-up account for {gaps} of {len(rows) * len(FIELDS)}. Check the terms and evidence gaps before inferring a trend."
    field = {
        "Executive": "Pricing",
        "Founder": "Core features",
        "Social media agency": "Positioning",
        "Consultant": "Core features",
    }[reader]
    lead = next((r for r in rivals if r["claims"][field]), None)
    if lead is None:
        return f"Rival evidence for {field.lower()} is insufficient. Verify that field before drawing a conclusion."
    prompt = {
        "Executive": "Check whether this offer changes the economics of the decision",
        "Founder": "Test whether buyers would switch for this capability",
        "Consultant": "Check this capability against the client's requirements",
        "Social media agency": "Test the relevance of this positioning with the intended audience",
    }[reader]
    claim = lead["claims"][field][0]
    name = literal(lead["name"])
    if not claim.casefold().startswith(name.casefold() + " "):
        claim = f"{name} · {claim}"
    return f"{claim} {prompt}."


def custom_brief(key, profiles, version=1, action=None, *, spec):
    bib = Bibliography()
    rows = []
    gaps = []
    disputes = []
    for name, profile in profiles.items():
        observed = profile["observed"]
        row = {
            "name": name,
            "observed": observed,
            "status": profile["status"],
            "offers": [],
            "events": [],
            "features": {},
            "updates": [],
            "claims": {},
        }
        for field in FIELDS:
            claims = row["claims"][field] = []
            status = profile["status"][field]
            if status != "Supported" and field not in ("Recent news", "Positioning"):
                gaps.append(f"- {literal(name)} · {field} · {status}")
            for item in profile["support"].get(field, []):
                ref = bib.cite(item, observed)
                if field == "Pricing":
                    if "inclusion" in item:
                        ref += " " + bib.cite(item["inclusion"], observed)
                    for offer in item["offers"]:
                        text = format_offer(offer)
                        if (
                            profile.get("amazon_url")
                            and item["provider"] != "Amazon.in"
                        ):
                            text = "Official · " + text
                        if offer["variant"] != offer["plan"]:
                            text += " · " + offer["variant"]
                        claims.append(f"{literal(text)} {ref}")
                        row["offers"].append({**offer, "cite": ref})
                    continue
                claim = f"{literal(item['quote'])} {ref}"
                if field == "Recent news":
                    day = item["published"]
                    claim = f"{day} · {claim}"
                    row["events"].append([day, ref])
                    row["updates"].append([day, claim])
                if field == "Core features":
                    groups = (
                        labels(item["quote"])
                        if spec.kind == "Physical product"
                        else sorted(feature_names(item["quote"]))
                    )
                    if groups:
                        for label in groups:
                            row["features"].setdefault(label, ref)
                        claim = f"**{', '.join(groups)}** · {claim}"
                    elif label := feature_label(item["quote"], name):
                        row["features"][label] = ref
                claims.append(claim)
            if field == "Pricing":
                for item in profile.get("unavailable_prices", []):
                    ref = bib.cite(item, observed)
                    text = format_offer(item["offers"][0])
                    claims.append(
                        f"Official listing · sold out · {literal(text)} {ref}"
                    )
            for item in profile["conflicts"].get(field, []):
                ref = bib.cite(item, observed)
                text = item["quote"]
                if field == "Pricing":
                    rate = item["offers"][0]
                    text = f"{format_offer(rate)} · {rate['variant']}"
                disputes.append(f"- {literal(name)} · {field} · {literal(text)} {ref}")
        row["buyers"] = " / ".join(
            claim
            for item, claim in zip(
                profile["support"].get("Positioning", []), row["claims"]["Positioning"]
            )
            if audience_evidence(item["quote"])
        )
        row["limit"] = " / ".join(
            f"{literal(item['quote'])} {bib.cite(item, observed)}"
            for item in profile["support"].get("Limitations", [])
        )
        if profile.get("unavailable_prices") and not row["offers"]:
            row["limit"] = " / ".join(
                filter(None, [row["limit"], *row["claims"]["Pricing"]])
            )
        if not row["buyers"]:
            gaps.append(f"- {literal(name)} · Target audience · Unverified")
        if not row["limit"]:
            gaps.append(f"- {literal(name)} · Limitations · Unverified")
        row["why"] = "Research target"
        if selection := profile.get("selection"):
            ref = (
                bib.cite(selection, "unknown")
                if selection["url"].startswith("https://")
                else ""
            )
            row["why"] = (
                f"{literal(selection['reason'])} {ref}" if ref else "Approved shortlist"
            )
        rows.append(row)
    when = max(r["observed"] for r in rows)
    views, omitted = visuals(spec, rows)
    action = action or ACTIONS[spec.audience]
    lines = [
        f"# {literal(spec.title)}",
        f"**{literal(spec.target)}** · {literal(spec.market)} · {literal(spec.geography)} · {literal(spec.buyer)}",
        f"{spec.kind} · {spec.audience} · Version {version} · As of {when}",
        f"## Decision · {literal(spec.objective)}",
        price_summary(rows),
        implication(spec.audience, rows),
        "## Suggested next step",
        literal(action),
        "## Comparison",
        *(f"**{v.kind}** · {v.caption}" for v in views),
        *omitted,
    ]
    products = [comparison_row(r) for r in rows]
    lines.extend(
        [
            matrix(products),
            *comparisons(
                products[0], products[1:], literal(spec.buyer), compare_price=pair_price
            ),
            *developments(products, spec.days),
        ]
    )
    for reader in dict.fromkeys(spec.stakeholders):
        lines.extend([f"## {reader}", implication(reader, rows), ACTIONS[reader]])
    if disputes:
        lines.extend(
            [
                "## Disputed entries",
                "Excluded from conclusions and charts pending confirmation.",
                "\n".join(disputes),
            ]
        )
    lines.extend(
        [
            "## Open questions",
            "\n".join(gaps)
            if gaps
            else "Confirm current availability and applicable purchase terms before acting.",
            "Missing means no qualifying evidence was found. Skipped means no vendor page was confirmed. Selection rationales are judgments based on discovery excerpts.",
            SOURCE_START,
            "## Evidence",
            *(
                f"{literal(r['name'])} · Recent news · Missing"
                for r in rows
                if r["status"]["Recent news"] == "Missing"
            ),
            *bib.lines,
            SOURCE_END,
        ]
    )
    return Draft(
        run_id=key,
        version=version,
        action=action,
        audience=spec.audience,
        stakeholders=spec.stakeholders,
        target=spec.target,
        days=spec.days,
        as_of=when,
        records=rows,
        views=views,
        markdown="\n\n".join(lines),
        domains=tuple(
            identity(p["website"]) or p["name"] for p in list(profiles.values())[1:]
        ),
    )
