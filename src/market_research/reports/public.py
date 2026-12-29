"""Prepare source-linked rows from collected public profiles."""

from datetime import date
from urllib.parse import quote, urlsplit

from ..asana import PRODUCTS, SCOPE
from ..evidence import FIELDS, feature_names
from ..pricing import format_offer, offers
from .briefing import PUBLIC_ACTIONS, citation, compose, literal
from .rates import prepare_rates


class Bibliography:
    def __init__(self):
        self.pages = {}
        self.lines = []
        self.dates = {}

    def cite(self, item, observed):
        url = quote(item["url"], safe=":/?&=%+._-")
        parts = urlsplit(url)
        if parts.scheme != "https" or not parts.hostname or parts.username:
            raise ValueError("Invalid source URL.")
        if url not in self.pages:
            n = len(self.pages) + 1
            self.pages[url] = n
            self.dates[url] = observed
            title = literal(item.get("title") or "Page title unavailable")
            published = item.get("published") or "unknown"
            self.lines.extend(
                [
                    f"### Source {n}",
                    f"{parts.hostname} · [{title}]({url}) · Published {published} · Retrieved {observed}",
                ]
            )
        elif self.dates[url] != observed and observed != "unknown":
            index = 2 * self.pages[url] - 1
            if observed not in self.lines[index]:
                self.lines[index] += f" · Also retrieved {observed}"
        return citation(self.pages[url], url)


def findings(key, profiles, version=1, action=None, *, spec=SCOPE, baseline=None):
    products = {p.domain: p for p in PRODUCTS}
    bib = Bibliography()
    rows = []
    details = []
    for domain, p in profiles.items():
        product = products[domain]
        when = p["observed"] or "unknown"
        priced = p.get("priced") or when
        row = {
            "domain": domain,
            "name": product.name,
            "observed": when,
            "priced": priced,
            "offers": [],
            "price_lines": [],
            "sources": {},
            "features": [],
            "event_date": "",
        }
        details.extend([f"## {product.name}", f"Checked {when} UTC", *p["issues"]])
        for field, col in zip(
            FIELDS, ["price", "feature", "position", "news"], strict=True
        ):
            item = p["evidence"].get(field)
            items = p.get("support", {}).get(field, [item] if item else [])
            if col == "price":
                items = [
                    entry
                    if "offers" in entry
                    else {**entry, "offers": list(offers(entry["quote"]))}
                    for entry in (p.get("prices") or items)
                ]
            if col == "news":
                items = [
                    i for i in items if valid_event(i.get("published"), when, spec.days)
                ]
                items = sorted(items, key=lambda i: i["published"], reverse=True)[:1]
            rating = p.get("confidence", {}).get(field)
            heading = f"**{field}**"
            if rating:
                heading += f" · {rating['score']}/3 · {rating['reason']}"
            details.append(heading)
            row["sources"][col] = [
                {k: entry.get(k) for k in ("url", "title", "published")}
                for entry in items
            ]
            citations = [
                bib.cite(
                    entry,
                    priced
                    if col == "price" or entry.get("provider") == "Official plan table"
                    else when,
                )
                for entry in items
            ]
            refs = list(dict.fromkeys(citations))
            summaries = []
            for entry, cite in zip(items, citations, strict=True):
                excerpt = literal(entry["quote"])
                if col == "price":
                    for offer in entry.get("offers", []):
                        label = format_offer(offer)
                        details.append(f"{label} {cite}")
                elif col == "feature":
                    if entry.get("provider") == "Official plan table":
                        excerpt = "Included in at least one plan · " + excerpt
                    row["features"] = sorted(
                        set(row["features"]) | feature_names(entry["quote"])
                    )
                elif col == "news":
                    row["event_date"] = entry["published"]
                    summaries.append(entry["published"] + " · " + excerpt)
                else:
                    summaries.append(excerpt)
                if col in ("price", "feature"):
                    details.append(f"{excerpt} {cite}")
            if items and col in ("position", "news"):
                details.append("See comparison " + " ".join(refs))
            if not items:
                details.append(
                    f"No verified news found in the last {spec.days} days."
                    if col == "news"
                    else "Missing evidence"
                )
            if col == "feature":
                summaries = row["features"]
            if col == "price":
                row["offers"], row["price_lines"] = prepare_rates(
                    items, citations, priced, domain
                )
                count = len(row["offers"])
                if count:
                    summaries = [
                        f"{count} eligible {'rate' if count == 1 else 'rates'}"
                    ]
                elif items:
                    statuses = {line[2] for line in row["price_lines"]}
                    if "Conflicting" in statuses:
                        summaries.append("Conflicting")
                    elif "Quote required" in statuses:
                        summaries.append("Contact sales")
                    else:
                        summaries.append("Unverified")
                    summaries.append("See pricing table")
            references = " ".join(refs)
            row[("event" if col == "news" else col) + "_refs"] = references
            row[col] = ((" · ".join(summaries) or "Unknown") + " " + references).strip()
        row["why"] = (
            product.buyer_reason
            + " "
            + bib.cite(
                {
                    "url": str(product.official),
                    "title": product.name + " · shortlist assessment",
                },
                "unknown",
            )
        )
        rows.append(row)
    if baseline:
        previous = {r["domain"]: r for r in baseline["records"]}
        for row in rows:
            old = previous.get(row["domain"])
            if old:
                row["prior_refs"] = {
                    col: " ".join(
                        dict.fromkeys(
                            bib.cite(
                                source,
                                old.get("priced", old["observed"])
                                if col == "price"
                                else old["observed"],
                            )
                            for source in sources
                        )
                    )
                    for col, sources in old.get("sources", {}).items()
                }
    return compose(
        key,
        spec,
        version,
        action
        or (
            "Verify dated developments and collect written quotes before setting priorities."
            if spec.audience == "Executive" and not any(r["event_date"] for r in rows)
            else PUBLIC_ACTIONS[spec.audience]
        ),
        rows,
        details,
        bib.lines,
        baseline,
        public=True,
    )


def valid_event(published, when, days):
    try:
        return (
            0 <= (date.fromisoformat(when) - date.fromisoformat(published)).days < days
        )
    except (TypeError, ValueError):
        return False
