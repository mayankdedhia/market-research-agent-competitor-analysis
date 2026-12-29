"""Synthesize reader sections and one cited Markdown document per review."""

import re
from hashlib import sha256

from pydantic import BaseModel, ConfigDict

from .profiles import comparisons, product_section
from .sample import DEFAULT_DOMAINS
from .views import SHARE, TERMS, View, select_views, share_view

ACTIONS = {
    "Consultant": "Ask the client whether guest access or an audit trail matters more before recommending a shortlist.",
    "Executive": "Monitor whether entry-level offers start including approval controls before changing packaging.",
    "Analyst": "Recheck comparable tiers before inferring a trend.",
    "Founder": "Test whether small studios will pay for approval controls without a full agency suite.",
    "Social media agency": "Test two messages about guest feedback and sign-off speed. Compare demo bookings per landing page visit.",
}


class Draft(BaseModel):
    model_config = ConfigDict(frozen=True)
    run_id: str
    version: int
    audience: str
    action: str
    markdown: str
    domains: tuple[str, ...] = DEFAULT_DOMAINS

    views: tuple[View, ...] = ()
    records: tuple[dict, ...] = ()
    as_of: str = ""
    target: str = ""
    stakeholders: tuple[str, ...] = ()
    days: int = 90

    @property
    def digest(self):
        return sha256(self.model_dump_json().encode()).hexdigest()


QUESTIONS = {
    "Executive": "Which development merits attention?",
    "Analyst": "What changed since the selected review?",
    "Founder": "Where could a new product stand out?",
    "Consultant": "Which trade-off should the client test?",
    "Social media agency": "Which buyer message should the team test?",
}
PUBLIC_ACTIONS = {
    "Executive": "Check adoption of the latest reported capability before changing the product roadmap.",
    "Analyst": "Recheck identical tiers and billing periods on the next collection date.",
    "Consultant": "Ask the client to trial one sprint with each finalist and verify the total team cost.",
    "Founder": "Test whether a small team can complete its first sprint with less setup.",
    "Social media agency": "Test a sprint-planning demo against a general team demo. Compare bookings per landing page visit.",
}


def literal(text):
    return re.sub(r"([\\`*_[\]<>|#!~$])", r"\\\1", " ".join(text.split()))


SUPERSCRIPTS = "⁰¹²³⁴⁵⁶⁷⁸⁹"


def citation(number, url):
    """Keep links portable across Markdown renderers with raw HTML disabled."""
    title = "" if url.startswith("#source-") else f' "Source {number}"'
    return f"[[{number}]]({url}{title})"


def field_text(record, col):
    # Older comparison snapshots use ordinary digits or "Source N".
    return re.sub(
        rf"\[(?:\[[0-9]+\]|(?:Source )?[0-9{SUPERSCRIPTS}]+)\]\([^)]+\)",
        "",
        record[col],
    ).strip()


def prices(record):
    return {tuple(o[t] for t in TERMS[:-1]): o["amount"] for o in record["offers"]}


def changes(rows, baseline, days):
    if not baseline:
        return "First baseline for this comparison. No prior brief selected."

    lines = [f"Selected baseline · {baseline['as_of']} · version {baseline['version']}"]
    previous = {r["domain"]: r for r in baseline["records"]}
    for r in rows:
        old = previous.get(r["domain"])
        if not old:
            lines.append(f"{r['name']} was outside the prior shortlist.")
            continue

        for col, field in [
            ("feature", "Feature mentions"),
            ("position", "Positioning excerpts"),
            ("news", "Dated news"),
        ]:
            if col == "news" and baseline.get("days") != days:
                lines.append(f"{r['name']} · News windows differ. No event comparison.")
                continue

            if col == "feature" and "features" in old and "features" in r:
                before_features = set(old["features"])
                after_features = set(r["features"])
                if before_features == after_features:
                    continue
                prior = r.get("prior_refs", {}).get(col, r["feature_refs"])
                differences = []
                for label, names, refs in (
                    ("Earlier only", before_features - after_features, prior),
                    (
                        "Current only",
                        after_features - before_features,
                        r["feature_refs"],
                    ),
                ):
                    if names:
                        differences.append(
                            f"{label} · {', '.join(sorted(names))} {refs}"
                        )
                lines.append(
                    f"{r['name']} · Feature mentions differ between snapshots. This may reflect coverage. "
                    + " ".join(differences)
                )
                continue
            if field_text(old, col) != field_text(r, col):
                ref = {"news": "event", "position": "position", "feature": "feature"}[
                    col
                ]
                prior = r.get("prior_refs", {}).get(col, r.get(ref + "_refs", ""))
                lines.append(
                    f"{r['name']} · {field} differ between snapshots. This may reflect coverage. {old['observed']} · {field_text(old, col)} {prior} → {r['observed']} · {r[col]}"
                )

        before, after = prices(old), prices(r)
        common = before.keys() & after.keys()
        if not common:
            lines.append(f"{r['name']} has no matching verified price.")
        for terms in sorted(common):
            prior = r.get("prior_refs", {}).get("price", r["price_refs"])
            label = (
                "Same observation date"
                if old.get("priced", old["observed"]) == r.get("priced", r["observed"])
                else "Prior and current rates"
            )
            lines.append(
                f"{r['name']} · {label} · {' / '.join(terms)} · {old.get('priced', old['observed'])} at {before[terms]} {prior} → {r.get('priced', r['observed'])} at {after[terms]} {r['price_refs']}"
            )
    return "\n\n".join(lines)


SOURCE_START = "<details>\n<summary>Sources</summary>"
SOURCE_END = "</details>"


def split_sources(markdown):
    """Recognize only our fixed wrapper. Keep all user content in safe Markdown."""
    body, marker, sources = markdown.rpartition("\n\n" + SOURCE_START + "\n\n")
    if marker and sources.endswith("\n\n" + SOURCE_END):
        return body, sources.removesuffix("\n\n" + SOURCE_END)
    return markdown, ""


def compose(
    key,
    spec,
    version,
    action,
    rows,
    details,
    bib,
    baseline,
    *,
    public,
    main,
):
    target = main["name"]
    title = "Asana alternatives" if public else "Canvasport competitor brief"
    when = max(
        (
            r["observed"]
            for r in [main, *rows]
            if r.get("observed", "unknown") != "unknown"
        ),
        default="unknown",
    )
    context = (
        "US · Small software teams"
        if public
        else "Synthetic demonstration · US creative teams"
    )
    views, omitted = select_views(spec, rows, target=main)
    latest = max(rows, key=lambda r: r["event_date"])
    comparison = changes(rows, baseline, spec.days)
    actions = PUBLIC_ACTIONS if public else ACTIONS

    def implication(reader):
        if reader == "Analyst":
            return comparison
        if reader == "Executive":
            return (
                f"Watch {latest['name']} · {latest['news']}"
                if latest["event_date"]
                else "Verify recent developments before changing priorities."
            )
        if reader == "Social media agency":
            return (
                "Test a message for the audience described by "
                + rows[0]["name"]
                + " · "
                + rows[0]["position"]
            )
        if reader == "Founder":
            return (
                "Test buyer overlap with "
                + " and ".join(r["name"] + " · " + r["position"] for r in rows[:2])
                + "."
            )
        return "Compare workflow fit before cost. " + " ".join(
            f"{r['name']} · {r['feature']}" for r in rows
        )

    lines = [
        f"# {title}",
        f"**{context}** · {spec.audience} · Version {version} · As of {when}",
        f"## {QUESTIONS[spec.audience]}",
        implication(spec.audience),
    ]
    if not public:
        amounts = [int(r["offers"][0]["amount"]) for r in [main, *rows]]
        lines.append(
            f"Entry plans span USD {min(amounts)} to {max(amounts)} per user per month, billed annually. "
            + " ".join(r["price_refs"] for r in [main, *rows])
        )
    if public and not any(r["offers"] for r in rows):
        lines.append(
            "No comparable paid rates are available. Request written quotes before ranking costs."
        )
    lines.extend([*omitted, "## Comparison"])
    lines.extend(f"**{v.kind}** · {v.caption}" for v in views)
    share = share_view(main, rows)
    if share:
        if not any(v.kind == SHARE for v in views):
            lines.append(f"**Market share** · {share.caption}")
        lines.append("\n".join(f"- {label}" for label in share.labels))
    else:
        lines.append(
            "**Market share** · Unavailable. No single verified dataset covers all selected products in the same category."
        )

    table = [
        f"| Product | Pricing | Core features | Positioning | News · {spec.days} days | Why selected | Target audience |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in [main, *rows]:
        table.append(
            "| "
            + " | ".join(
                r[k]
                for k in (
                    "name",
                    "price",
                    "feature",
                    "fit" if "fit" in r else "position",
                    "news",
                    "why",
                    "buyers",
                )
            )
            + " |"
        )
    lines.extend(
        [
            "\n".join(table),
            *comparisons(main, rows),
            *details,
            *(line for row in rows for line in product_section(row)),
            "## Suggested next step",
            literal(action),
        ]
    )
    for reader in dict.fromkeys(spec.stakeholders):
        lines.extend(
            [
                f"## {reader} · {QUESTIONS[reader]}",
                implication(reader),
                "Hypothesis · " + actions[reader],
            ]
        )
    if baseline and "Analyst" not in (spec.audience, *spec.stakeholders):
        lines.extend(["## Changes since last review", comparison])
    lines.extend(
        [
            "## Open questions",
            "Which terms and capabilities apply to this buyer? Unknown means evidence is missing. Confirm offer conditions and publication dates before acting.",
            SOURCE_START,
            "## Evidence",
            *bib,
            SOURCE_END,
        ]
    )
    return Draft(
        run_id=key,
        version=version,
        audience=spec.audience,
        action=action,
        markdown="\n\n".join(lines),
        domains=tuple(r["domain"] for r in rows),
        records=rows,
        views=views,
        target=target,
        as_of=when,
        stakeholders=spec.stakeholders,
        days=spec.days,
    )
