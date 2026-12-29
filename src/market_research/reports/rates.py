"""Offer-level evidence used by the price table, charts and baseline comparison."""

import re
from decimal import Decimal

from ..official import canonical
from ..pricing import assess_rates, format_offer, monthly_amount, rate_key

# Candidates for an entry comparison, not a claim about the entire catalog.
ENTRY_LABELS = {
    "entry",
    "basic",
    "starter",
    "standard",
    "unlimited",
    "core",
    "team",
    "essentials",
}


def prepare_rates(items, citations, observed, domain):
    statuses = assess_rates(items)
    lines = {}
    verified = {}
    for item, cite in zip(items, citations, strict=True):
        text = item["quote"].casefold()
        rates = item.get("offers", [])

        def add(label, monthly, status, cite=cite):
            lines.setdefault((label, monthly, status), {}).setdefault(cite, None)

        if "contact sales" in text:
            add("Contact sales", "—", "Quote required")
        if re.search(r"\bfree (?:forever|plan|tier|for up to)\b", text) and not any(
            o["plan"].startswith("free") for o in rates
        ):
            add("Free plan mentioned", "—", "Check limits")
        if not rates and "contact sales" not in text and "free" not in text:
            add("No complete tier or rate", "—", "Review excerpt")
        if (
            not rates
            and "free" in text
            and not re.search(r"\bfree (?:forever|plan|tier|for up to)\b", text)
        ):
            add("Free offer mentioned", "—", "Check terms")
        for o in rates:
            key = rate_key(o)
            status = statuses.get(key, "Needs review")
            if (
                status == "Single source"
                and item.get("provider") == "Official pricing page"
                and canonical(domain, item["url"])
            ):
                status = "Official page"
            if o.get("gaps") or o.get("reference"):
                status = "Needs review"
            if observed == "unknown":
                status = "Date missing"
            monthly = "—"
            if status in {
                "Official page",
                "Corroborated",
                "Single source",
                "Conflicting",
            }:
                amount = monthly_amount(o)
                monthly = f"{o['currency']} {amount} per {o['unit']}"
                if o["period"] == "year":
                    monthly += f" ({o['amount']} ÷ 12)"
                if (
                    status in {"Official page", "Corroborated"}
                    and Decimal(amount) > 0
                    and not o["plan"].startswith("free")
                ):
                    verified.setdefault(
                        key,
                        {
                            **o,
                            "amount": amount,
                            "period": "month",
                            "region": "US",
                            "observed": observed,
                            "refs": [],
                        },
                    )
                    if cite not in verified[key]["refs"]:
                        verified[key]["refs"].append(cite)
            add(format_offer(o), monthly, status)
    table = [[*fields, " ".join(refs)] for fields, refs in lines.items()]
    return list(verified.values()), table


def chart_rates(records):
    """Keep exact tiers and add a distinct entry comparison only across different names."""
    candidates = {}
    for row in records:
        for source in row["offers"]:
            rate = {
                **source,
                "name": row["name"],
                "cite": " ".join(source.get("refs", [])) or row["price_refs"],
            }
            yield rate
            if rate["plan"] not in ENTRY_LABELS or Decimal(rate["amount"]) <= 0:
                continue
            group = tuple(
                rate[k]
                for k in ("region", "currency", "unit", "period", "billing", "observed")
            )
            by_name = candidates.setdefault(group, {})
            previous = by_name.get(rate["name"])
            if not previous or Decimal(rate["amount"]) < Decimal(previous["amount"]):
                by_name[rate["name"]] = rate
    for group in candidates.values():
        if len({o["plan"] for o in group.values()}) > 1:
            for o in group.values():
                yield {
                    **o,
                    "plan": "entry paid",
                    "name": f"{o['name']} · {o['plan'].title()}",
                }


def price_table(rows):
    table = [
        "| Product | Quoted terms | Monthly equivalent | Evidence | Checked / sources |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        lines = r.get("price_lines")
        if lines is None:
            lines = [
                [
                    format_offer(o),
                    f"{o['currency']} {o['amount']} per {o['unit']}",
                    "Synthetic",
                    r["price_refs"],
                ]
                for o in r["offers"]
            ]
        for label, monthly, status, refs in lines or [
            ["Unknown", "—", "No pricing evidence", ""]
        ]:
            table.append(
                f"| {r['name']} | {label} | {monthly} | {status} | {r.get('priced', r['observed'])} {refs} |"
            )
    return "\n".join(table)
