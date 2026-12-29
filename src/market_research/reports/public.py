"""Prepare source-linked rows from collected public profiles."""

import re
from datetime import date
from urllib.parse import quote, urlsplit

from ..asana import PRODUCTS, SCOPE, TARGET
from ..evidence import FIELDS, audience_segments, feature_names
from ..market_share import TITLE, URL
from ..pricing import format_offer, offers
from .briefing import PUBLIC_ACTIONS, citation, compose, literal
from .profiles import POSITIONING, entry_rate
from .rates import prepare_rates

# Tie-break equally supported mentions by relevance to small software teams.
PRIORITY = (
    "sprint planning",
    "sprints",
    "backlogs",
    "issue tracking",
    "bug tracking",
    "kanban",
    "boards",
    "dependencies",
    "gantt",
    "automations",
    "time tracking",
)


def ranked_features(items, citations):
    sources = {}
    for item, cite in zip(items, citations, strict=True):
        for name in feature_names(item["quote"]):
            sources.setdefault(name, {})[cite] = None

    def rank(name):
        priority = PRIORITY.index(name) if name in PRIORITY else len(PRIORITY)
        return -len(sources[name]), priority, name

    return {name: " ".join(sources[name]) for name in sorted(sources, key=rank)}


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
    products = {p.domain: p for p in (TARGET, *PRODUCTS)}
    bib = Bibliography()
    rows = []
    warnings = []
    notes = []
    # Older saved runs have no target profile. Never invent observations on revision.
    main = {
        "name": TARGET.name,
        "features": [],
        "feature_refs": "",
        "feature": "Unknown",
        "price": "Unknown",
        "offers": [],
        "position": "Unknown",
        "news": "Unknown",
        "why": "Main product · Not collected in this run",
        "buyers": "Unknown",
        "event_date": "",
    }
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
        if p["issues"]:
            warnings.append(f"**{product.name}** · " + " ".join(p["issues"]))
        if (
            any(p["evidence"].values())
            or p.get("prices")
            or any(p.get("support", {}).values())
        ):
            notes.append(f"### {product.name} supporting evidence")
        for field, col in zip(
            FIELDS, ["price", "feature", "position", "news", "buyers"], strict=True
        ):
            item = p["evidence"].get(field)
            items = p.get("support", {}).get(field, [item] if item else [])
            if col == "buyers" and not items:
                # Reuse explicit segments in validated excerpts from earlier snapshots.
                position = p["evidence"].get("Positioning")
                if position and audience_segments(position["quote"]):
                    items = [position]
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
                # Keep all distinct events for the chart, newest first for the summary.
                unique = {}
                for event in items:
                    key_text = " ".join(event["quote"].casefold().split()).rstrip(".!?")
                    unique.setdefault((event["published"], key_text), event)
                items = sorted(
                    unique.values(), key=lambda i: i["published"], reverse=True
                )
            if items and col != "news":
                notes.append(f"**{field}**")
            row["sources"][col] = [
                {k: entry.get(k) for k in ("url", "title", "published")}
                for entry in items
            ]
            citations = [
                bib.cite(
                    entry,
                    priced
                    if col == "price" or entry.get("provider") == "Official plan table"
                    else entry.get("observed", when),
                )
                for entry in items
            ]
            refs = list(dict.fromkeys(citations))
            summaries = []
            for entry, cite in zip(items, citations, strict=True):
                excerpt = literal(entry["quote"])
                if col == "price":
                    if entry.get(
                        "provider"
                    ) == "Official pricing page" and not entry.get("offers"):
                        limit = re.search(
                            r"Free (?:forever for |for up to |forever.*?· )(\d+) (users|collaborators per Workspace)\b",
                            entry["quote"],
                            re.IGNORECASE,
                        )
                        if limit:
                            row["free_limit"] = (int(limit[1]), limit[2], cite)
                    for offer in entry.get("offers", []):
                        label = format_offer(offer)
                        notes.append(f"{label} {cite}")
                elif col == "feature":
                    if entry.get("provider") == "Official plan table":
                        excerpt = "Included in at least one plan · " + excerpt
                elif col == "buyers":
                    summaries.extend(audience_segments(entry["quote"]))
                elif col == "news":
                    row.setdefault("events", []).append((entry["published"], cite))
                    if not row["event_date"]:
                        row["event_date"] = entry["published"]
                        summaries.append(entry["published"] + " · " + excerpt)
                    else:
                        notes.append(f"{entry['published']} · {excerpt} {cite}")
                else:
                    summaries.append(excerpt)
                if col != "news":
                    notes.append(f"{excerpt} {cite}")
            if col == "buyers":
                summaries = list(dict.fromkeys(summaries))[:3]
            if col == "feature":
                ranked = ranked_features(items, citations)
                row["features"] = sorted(ranked)
                row["highlights"] = summaries = list(ranked)[:5]
                row["feature_citations"] = {f: ranked[f] for f in summaries}
            if col == "position":
                # Prefer a short vendor statement naming a concrete task over a generic slogan.
                for entry, cite in zip(items, citations, strict=True):
                    quote = entry["quote"]
                    if len(quote) <= 190 and re.search(
                        r"\b(?:plan|track|assign|coordinate|organize|prioritize|schedule|review|manage)\b.{1,55}\b(?:work|sprints?|projects?|tasks?|bugs?|issues?|deadlines?|releases?)\b",
                        quote,
                        re.IGNORECASE,
                    ):
                        row["fit"] = literal(quote) + " " + cite
                        break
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
                    summaries.append("See Sources")
            references = " ".join(refs[:1] if col == "news" else refs)
            row[("event" if col == "news" else col) + "_refs"] = references
            row[col] = ((" · ".join(summaries) or "Unknown") + " " + references).strip()
        if domain == TARGET.domain:
            row["why"] = "Main product"
            if "fit" not in row and row["features"]:
                row["fit"] = (
                    "Teams can organize work with "
                    + ", ".join(row["highlights"][:3])
                    + ". "
                    + row["feature_refs"]
                )
            main = row
        else:
            fit_ref = bib.cite(
                {
                    "url": str(product.official),
                    "title": product.name + " · shortlist assessment",
                },
                "unknown",
            )
            row["why"] = product.buyer_reason + " " + fit_ref
            row.setdefault("fit", POSITIONING[product.name] + " " + fit_ref)
            rows.append(row)
        if rate := entry_rate(row):
            conditions = []
            if "per_user" in rate:
                conditions.append("based on a " + rate["unit_basis"])
            if rate.get("note"):
                conditions.append(rate["note"])
            terms = " · ".join(["billed annually", *conditions])
            row["price"] = (
                f"{rate['plan'].title()} · USD {rate['amount']} per user per month, {terms} {rate['cite']}"
            )
        if not row["event_date"]:
            row["news"] = f"No verified news in the last {spec.days} days."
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
    if snapshot := profiles.get(TARGET.domain, {}).get("market_share"):
        cite = bib.cite({"url": URL, "title": TITLE}, snapshot["observed"])
        main["market_share"] = {
            **snapshot,
            "cite": cite,
            "scope": "Worldwide project collaboration · 6sense estimates based on tracked customer counts. This broader category includes Slack and G Suite. It does not measure US revenue or the small-team segment.",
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
        ["## Collection notes", *warnings] if warnings else [],
        [*bib.lines, *notes],
        baseline,
        public=True,
        main=main,
    )


def valid_event(published, when, days):
    try:
        return (
            0 <= (date.fromisoformat(when) - date.fromisoformat(published)).days < days
        )
    except (TypeError, ValueError):
        return False
