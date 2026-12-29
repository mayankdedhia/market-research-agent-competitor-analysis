"""Reconcile grounded first-party excerpts by plan and commitment."""

import re
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from urllib.parse import urlsplit

SEPARATE_TERMS = "Different plans, units or billing terms are shown separately."
PLAN = r"\b(free(?: forever)?|team|plus|advanced|essentials|growth|enterprise plus|core|standard|premium|enterprise|basic|pro|business(?: plus)?|unlimited|starter|ultimate)\b"
UNIT = r"\b(user|member|seat|person)s?\b"
BASIS = r"(?:per\s+|/\s*|a\s+)(month|year|mo|yr)\b"
CYCLE = r"\b(annual(?:ly)?|yearly|billed monthly|monthly billing)\b"


MONEY = re.compile(
    r"(?P<symbol>\busd\s*\$?|\bus\$|(?<!\w)\$)\s*(?P<number>\d+(?:\.\d{1,2})?)(?!\d|[.,]\d)\s*(?P<usd>usd\b)?",
    re.IGNORECASE,
)


def one(pattern, text):
    matches = set(re.findall(pattern, text))
    return matches.pop() if len(matches) == 1 else None


# Tier names also occur as adjectives in descriptions of included features.
BENEFIT = re.compile(
    r"\s+(?:boards?|cards?|members?|users?|guests?|features?|storage|automation|"
    r"integrations?|projects?|tasks?|workspaces?|attachments?|templates?|dashboards?|"
    r"reports?|views?|support|security|access|collaboration|tools?|teams?|controls?|"
    r"workflows?|functions?|functionality|credits?|model usage|power-ups?)\b"
)


def tier_labels(text):
    for match in re.finditer(PLAN, text):
        tail = text[match.end() :]
        if match[1] in {
            "unlimited",
            "team",
            "plus",
            "advanced",
            "free",
            "free forever",
        } and not (
            re.match(r"\s*(?:plan\b|tier\b|[:|–-]?\s*(?:usd\b|(?:us)?\$))", tail)
            or re.search(r"(?:plan|tier)[: ]+$", text[: match.start()])
        ):
            continue
        if not BENEFIT.match(tail):
            yield match


def offers(excerpt):
    """Keep the context of each plan. Only a parenthesized alternate rate
    can share the preceding rate's unit, price period and explicit currency.
    """
    text = excerpt.casefold()
    text = re.sub(r"(?<![\w.$])([0-9]+(?:\.\d{1,2})?)\s*usd\b", r"usd \1", text)
    tiers = list(tier_labels(text))
    for i, tier in enumerate(tiers):
        end = tiers[i + 1].start() if i + 1 < len(tiers) else len(text)
        segment = text[tier.end() : end]
        rates = list(MONEY.finditer(segment))
        context = text[: tier.start()] if i == 0 else ""
        previous = None
        for j, rate in enumerate(rates):
            stop = rates[j + 1].start() if j + 1 < len(rates) else len(segment)
            before = segment[: rate.start()]
            alternate = (
                before.rstrip().endswith("(") and ")" in segment[rate.end() : stop]
            )
            clause = segment[0 if j == 0 else rate.start() : stop]
            if alternate:
                clause = segment[rate.start() : stop].split(")", 1)[0]
            unit = one(UNIT, clause)
            period = one(BASIS, clause)
            # A parenthesized annual total overrides the preceding monthly basis.
            if re.search(r"\b(?:annual|yearly) (?:price|total|cost)\b", clause):
                period = "year"
            billing = one(
                CYCLE,
                clause[clause.index("(") + 1 :]
                if alternate and "(" in clause
                else clause,
            )
            currency = "USD" if rate["symbol"] != "$" or rate["usd"] else None
            if alternate and previous:
                unit = unit or previous["unit"]
                period = period or previous["period"]
                currency = currency or previous["currency"]
            offer = {
                "plan": tier[1],
                "amount": str(Decimal(rate["number"])),
                "currency": currency,
                "unit": unit,
                "period": {"mo": "month", "yr": "year"}.get(period, period),
                "billing": ("monthly" if "monthly" in billing else "annual")
                if billing
                else None,
            }
            gaps = [name for name, value in offer.items() if not value]
            if period in ("year", "yr") and billing and "monthly" in billing:
                gaps.append("inconsistent billing")
            if re.search(
                r"\b(?:regular price|list price|was|normally|save \d+%)", segment
            ):
                gaps.append("promotional or reference price")
                if re.search(
                    r"(?:regular price|list price|was|normally)\s*:?\s*$", before
                ):
                    offer["reference"] = True
            if re.search(
                r"\b(?:from|starting|discount|up to|first|introductory|minimum|trial)\b",
                context + segment,
            ) or re.search(r"\d+\s+(?:seats?|users?|people|members?)\b", text):
                gaps.append("offer conditions")
            if len(re.findall(r"\d+(?:\.\d+)?", clause)) > 1:
                gaps.append("multiple figures")
            if len(rates) > 1 and not (
                alternate or segment[:stop].rstrip().endswith("(") or billing
            ):
                gaps.append("ambiguous rates")
            if gaps:
                offer["gaps"] = gaps
            yield offer
            previous = offer


def terms(excerpt):
    """Return a single unambiguous offer for callers requiring one price."""
    rates = list(offers(excerpt))
    if not rates:
        return None, ["plan name or rate"]
    if len(rates) > 1:
        return None, ["multiple rates"]
    if gaps := rates[0].get("gaps"):
        return None, gaps
    return rates[0], []


def format_offer(offer):
    label = f"{offer['plan'].title()} · {offer['currency'] or 'currency unclear'} {offer['amount']}"
    if offer.get("reference"):
        label += " (reference price)"
    for key in ("unit", "period"):
        if offer[key]:
            label += f" per {offer[key]}"
    if offer["billing"]:
        label += f" · {offer['billing']} billing"
    if offer.get("note"):
        label += " · " + offer["note"]
    if offer.get("gaps"):
        label += " · Verify " + ", ".join(offer["gaps"])
    return label


def monthly_amount(offer):
    """Divide once and round only for presentation. Never change the commitment."""
    if offer.get("billing") == "one-time":
        raise ValueError("One-time purchases have no monthly equivalent.")
    amount = Decimal(offer["amount"])
    if offer["period"] == "year":
        return str((amount / 12).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    return offer["amount"]


def rate_key(offer):
    return tuple(offer[k] for k in ("plan", "currency", "unit", "billing"))


def assess_rates(items):
    """Compare exact annual totals, so rounding cannot mask a disagreement."""
    groups = defaultdict(list)
    for item in items:
        url = urlsplit(item["url"])
        page = ((url.hostname or "").removeprefix("www."), url.path.rstrip("/"))
        for rate in item.get("offers", []):
            if (
                rate.get("gaps")
                or rate.get("reference")
                or not all(rate_key(rate))
                or rate["period"] not in {"month", "year"}
            ):
                continue
            total = Decimal(rate["amount"]) * (12 if rate["period"] == "month" else 1)
            groups[rate_key(rate)].append((total, page))
    return {
        key: (
            "Conflicting"
            if len({a for a, _ in entries}) > 1
            else "Single source"
            if len({page for _, page in entries}) < 2
            else "Corroborated"
        )
        for key, entries in groups.items()
    }


def reconcile(items):
    issues = []
    for item in items:
        excerpt = item["quote"]
        item.pop("terms", None)
        rates = list(offers(excerpt))
        item["offers"] = rates
        if "contact sales" in excerpt.casefold():
            issues.append("Contact sales for a quote.")
        if not rates and "contact sales" not in excerpt.casefold():
            issues.append("Pricing needs review for plan name or rate.")
        for price in rates:
            if price.get("gaps"):
                issues.append(
                    f"{price['plan'].title()} needs review for "
                    + ", ".join(price["gaps"])
                    + "."
                )
            elif len(rates) == 1:
                item["terms"] = price
    groups = assess_rates(items)
    if len(groups) > 1:
        issues.append(SEPARATE_TERMS)
    for (plan, currency, unit, billing), status in groups.items():
        label = f"{plan.title()} · {currency} per {unit} · {billing} billing"
        if status == "Conflicting":
            issues.append(f"Conflicting prices for {label}. Check the cited offers.")
        elif status == "Single source":
            issues.append(f"Only one source for {label}.")
    return list(dict.fromkeys(issues))
