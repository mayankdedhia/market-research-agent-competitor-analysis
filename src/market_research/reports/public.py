"""Prepare source-linked rows from collected public profiles."""

from datetime import date
from urllib.parse import quote, urlsplit

from ..asana import PRODUCTS, SCOPE
from ..evidence import CAPABILITY, FIELDS
from ..pricing import format_offer
from .briefing import PUBLIC_ACTIONS, compose, literal
from .views import TERMS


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
        return f"[Source {self.pages[url]}]({url})"


def findings(key, profiles, version=1, action=None, *, spec=SCOPE, baseline=None):
    products = {p.domain: p for p in PRODUCTS}
    bib = Bibliography()
    rows = []
    details = []
    for domain, p in profiles.items():
        product = products[domain]
        when = p["observed"] or "unknown"
        row = {
            "domain": domain,
            "name": product.name,
            "observed": when,
            "offers": [],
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
                items = p.get("prices") or items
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
            refs = []
            summaries = []
            for entry in items:
                cite = bib.cite(entry, when)
                if cite not in refs:
                    refs.append(cite)
                excerpt = literal(entry["quote"])
                if col == "price":
                    for offer in entry.get("offers", []):
                        label = format_offer(offer)
                        if label not in summaries:
                            summaries.append(label)
                        details.append(f"{label} {cite}")
                        if (
                            rating
                            and rating["score"] == 3
                            and not p.get("pricing_issues")
                            and not offer.get("gaps")
                            and not offer.get("reference")
                            and all(offer.get(k) for k in TERMS[1:-1])
                            and when != "unknown"
                        ):
                            row["offers"].append(
                                dict(offer, region="US", observed=when)
                            )
                elif col == "feature":
                    row["features"] = sorted(
                        set(row["features"])
                        | {m[0].lower() for m in CAPABILITY.finditer(entry["quote"])}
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
            if col == "price" and items and not row["offers"]:
                issues = " ".join(p["issues"]).lower()
                status = (
                    "Conflicting"
                    if "conflicting" in issues
                    else "Contact sales"
                    if "contact sales" in issues
                    else "Unverified"
                )
                summaries.insert(0, status)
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
                            bib.cite(source, old["observed"]) for source in sources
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
