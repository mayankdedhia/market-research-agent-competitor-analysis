"""Offer-level evidence used by the price table, charts and baseline comparison."""

import re
from decimal import ROUND_HALF_UP, Decimal

from ..official import canonical
from ..pricing import assess_rates, format_offer, monthly_amount, rate_key

# Group names describe price tiers only. Product capabilities can differ.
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
                    team = re.fullmatch(r"team of ([1-9][0-9]*)", o["unit"])
                    derived = {}
                    if team and o["period"] == "year":
                        seats = int(team[1])
                        per_user = (Decimal(o["amount"]) / (12 * seats)).quantize(
                            Decimal("0.01"), rounding=ROUND_HALF_UP
                        )
                        monthly += f" · {o['currency']} {per_user} per user ({o['amount']} ÷ {seats} ÷ 12)"
                        derived["per_user"] = str(per_user)
                    verified.setdefault(
                        key,
                        {
                            **o,
                            **derived,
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


def category(plan):
    if plan in ENTRY_LABELS:
        return "Entry"
    if plan in {"premium", "business", "advanced", "pro"}:
        return "Advanced"
    return plan.title()


def chart_rates(records):
    """Use the per-user equivalent for charts while retaining original baseline units."""
    for row in records:
        for source in row["offers"]:
            amount = source.get("per_user", source["amount"])
            if Decimal(amount) <= 0:
                continue
            yield {
                **source,
                "amount": amount,
                "unit": "user" if "per_user" in source else source["unit"],
                "category": category(source["plan"]),
                "name": row["name"],
                "cite": " ".join(source.get("refs", [])) or row["price_refs"],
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
