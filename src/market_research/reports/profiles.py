"""Reader-facing workflow examples and evidence-based comparisons."""

from decimal import Decimal

from .rates import chart_rates

# Illustrate a use case for each normalized feature, without assuming plan limits.
WORKFLOWS = {
    "boards": "Group tasks by stage so the team can see what is waiting for review. A column full of unfinished tasks can signal a bottleneck.",
    "kanban boards": "Move design work from draft through review to approval. A crowded review column shows where feedback is holding up delivery.",
    "kanban": "Visualize work as it moves between stages. Look for queues that keep the team from finishing work already started.",
    "backlogs": "Keep proposed work separate from the current sprint. Before planning, put urgent bugs ahead of lower-priority improvements.",
    "sprints": "Group work into short delivery cycles. Compare what the team committed to with what it finished.",
    "sprint planning": "Select work for the next development cycle. Check that the team has room for urgent fixes alongside planned features.",
    "issue tracking": "Follow a reported problem from intake through resolution. Use the issue record to coordinate the handoff between engineering and testing.",
    "bug tracking": "Record a defect and the steps needed to reproduce it. Keep the report available when a tester verifies the fix.",
    "dependencies": "Connect tasks that must happen in sequence. Check which downstream work is at risk when a prerequisite slips.",
    "automations": "Use rules for recurring handoffs. For example, test whether moving a task into review can alert the next person.",
    "calendar view": "See work by due date. Check for overlapping deadlines before committing to a release date.",
    "list view": "Scan tasks in a single list. Use it to review outstanding work during a team check-in.",
    "table view": "Compare task details across rows and columns. Scan for missing owners or deadlines before a planning meeting.",
    "map view": "See location-based work geographically. Group nearby assignments when coordinating field work.",
    "timeline": "Lay out work over time. Look for overlapping milestones or deadlines that need to move together.",
    "gantt": "Plot tasks as bars across a project schedule. Compare their durations to spot work that could delay a release.",
    "whiteboards": "Sketch ideas and map a workflow visually. Use the sketch to agree on scope before creating tasks.",
    "time tracking": "Record time spent on work. Compare actual effort with estimates before planning the next cycle.",
    "checklists": "Break one task into smaller steps. A release checklist can keep testing and documentation from being overlooked.",
    "cards": "Represent each work item on a card. Move it between stages so teammates can follow progress.",
    "custom fields": "Capture project-specific details such as severity or release number. Use consistent values to compare tasks across projects.",
    "dashboards": "Bring project indicators together in one view. Review overdue work and open issues before a status meeting.",
    "reporting": "Summarize activity across tasks. Compare completed work with outstanding items when reviewing progress.",
    "templates": "Reuse a project structure for recurring work. Start each release with the same review and testing steps.",
    "forms": "Collect requests in a consistent format. Ask for reproduction steps when a teammate submits a bug.",
    "permissions": "Control who can view or change work. Review access before inviting external collaborators.",
    "integrations": "Connect the project tool with other systems. Check which updates can move between tools without manual entry.",
    "notifications": "Alert teammates when work changes. Choose which updates need immediate attention.",
    "filters": "Narrow a long task list to the items that need attention. Focus a stand-up on blocked or overdue work.",
    "roadmaps": "Show planned work across releases. Use the sequence to explain which initiatives come first.",
    "subtasks": "Divide a larger task into smaller pieces. Track individual steps while keeping their parent deliverable visible.",
    "guest reviews": "Invite clients to review work before delivery. Gather their feedback while the design is still open to revision.",
    "review queues": "See which drafts are waiting for feedback. Tackle older requests before they delay delivery.",
    "version history": "Follow changes across revisions. Check the previous draft when a reviewer questions an edit.",
    "audit logs": "Trace recorded changes to a project. Use the history to investigate a disputed approval.",
    "approval roles": "Define who can sign off on work. Separate feedback from the final approval decision.",
    "comments": "Discuss feedback alongside the work. Refer back to earlier decisions when revising a draft.",
}

# Editorial fit assessments linked to the same official pages as shortlist scoring.
POSITIONING = {
    "Jira": "Software teams can use Scrum boards to plan a sprint and track issues through delivery.",
    "ClickUp": "Development teams can plan sprint work and track bugs in the same workspace.",
    "Trello": "Small teams can move cards across a board to track work from backlog to completion.",
    "monday dev": "Product and engineering teams can connect roadmap priorities to sprints and releases.",
    "Wrike": "Teams coordinating multiple projects can organize tasks across departments. Check whether the enterprise focus fits a small team.",
    "SmartSuite": "Governance and risk teams can organize portfolio work. Its fit for sprint planning is less clear.",
    "Kiteframe": "Small design studios can organize drafts on a board and invite clients to review them.",
    "Loopnest": "Distributed creative teams can queue drafts for review and follow changes across versions.",
    "Proofharbor": "Regulated agencies can assign sign-off responsibilities and trace decisions in an audit log.",
    "Inkpad": "Small agencies can collect comments on drafts and see which reviews are still pending.",
}


def product_section(row):
    name = row["name"]
    yield f"## {name}"
    yield row.get("fit", row["position"])
    yield "**Target audience** · " + row["buyers"]
    yield "**Top features**"
    bullets = []
    for feature in row.get("highlights", row["features"])[:5]:
        key = feature.casefold()
        description = WORKFLOWS.get(key)
        if not description:
            if "workflow" in key:
                description = "Define repeatable steps for recurring work. Test the handoff between the person doing the work and the reviewer."
            else:
                description = f"Use this capability to {key} during a delivery cycle. Try it on one real project to see how much manual coordination it saves."
        refs = row.get("feature_citations", {}).get(feature, row["feature_refs"])
        label = "Gantt" if key == "gantt" else feature.capitalize()
        bullets.append(f"- **{label}** — {description} {refs}")
    yield "\n".join(bullets) or "Missing evidence for individual features."


def entry_rate(row):
    return min(
        (
            o
            for o in chart_rates([row])
            if o["category"] == "Entry"
            and o["billing"] == "annual"
            and o["unit"] == "user"
            and o["currency"] == "USD"
            and o["region"] == "US"
            and o["period"] == "month"
        ),
        key=lambda o: Decimal(o["amount"]),
        default=None,
    )


def differences(row, others):
    if not all(other["features"] for other in others):
        return []
    known = {f.casefold() for other in others for f in other["features"]}
    ordered = dict.fromkeys([*row.get("highlights", []), *row["features"]])
    return [f for f in ordered if f.casefold() not in known]


def feature_ref(row, feature):
    return row.get("feature_citations", {}).get(feature, row["feature_refs"])


def matrix(rows):
    lines = [
        "| Product | Pricing | Core features | Key differentiators | Limitations | Target audience | Why selected |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        unique = differences(row, [other for other in rows if other is not row])
        distinct = ", ".join(f"{f} {feature_ref(row, f)}" for f in unique[:2])
        limit = row.get("limit", "")
        if "free_limit" in row:
            count, unit, ref = row["free_limit"]
            limit = f"Free plan · {count} {unit} {ref}"
        cells = [
            row["name"],
            row["price"],
            row["feature"],
            distinct
            or ("None established" if all(r["features"] for r in rows) else "Unknown"),
            limit or "Unverified",
            row["buyers"],
            row["why"],
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return (
        "\n".join(lines)
        + "\n\nKey differentiators are features mentioned only for that product in the reviewed sources. Other products may also support them."
    )


def developments(rows, days):
    updates = [
        f"- **{row['name']}** · {row['news']}" for row in rows if row.get("event_date")
    ]
    if updates:
        yield f"## Recent developments · {days} days"
        yield "\n".join(updates)


def entry_price(target, row):
    base, rate = entry_rate(target), entry_rate(row)
    name, main = row["name"], target["name"]
    if rate and base and Decimal(rate["amount"]) != Decimal(base["amount"]):
        cheaper = Decimal(rate["amount"]) < Decimal(base["amount"])
        return cheaper, (
            f"{name} {rate['plan'].title()} lists USD {rate['amount']} versus USD {base['amount']} for {main} {base['plan'].title()} per user per month with annual billing. "
            + (
                f"{name} · {rate['observed']}. {main} · {base['observed']}. "
                if rate["observed"] != base["observed"]
                else ""
            )
            + (
                f"The {name} rate assumes a {rate['unit_basis']}. "
                if "per_user" in rate
                else ""
            )
            + (
                "USD inferred from the US page. "
                if any("inferred" in o.get("note", "") for o in (rate, base))
                else ""
            )
            + f"{rate['cite']} {base['cite']}"
        )


def comparisons(target, rows, buyer, *, compare_price=entry_price):
    yield "## Head-to-head comparisons"
    for row in rows:
        name, main = row["name"], target["name"]
        yield f"### {main} vs {name}"
        pros, cons = [], []
        cheaper_name = None
        if result := compare_price(target, row):
            cheaper, detail = result
            cheaper_name = name if cheaper else main
            (pros if cheaper else cons).append(detail)
        for product in (target, row):
            if product.get("limit"):
                yield f"**Constraint for {product['name']}** · {product['limit']}"
        if "free_limit" in row and "free_limit" in target:
            seats, unit, ref = row["free_limit"]
            base_seats, base_unit, base_ref = target["free_limit"]
            if seats != base_seats:
                side = pros if seats > base_seats else cons
                side.append(
                    f"On the free plan, {name} allows {seats} {unit} compared with {base_seats} {base_unit} on {main}. {ref} {base_ref}"
                )
        trials = []
        for source, other, side in ((row, target, pros), (target, row, cons)):
            distinct = differences(source, [other])
            if not distinct:
                continue
            feature = distinct[0]
            trials.append(
                f"test {source['name']} for {feature} {feature_ref(source, feature)}"
            )
            benefit = WORKFLOWS.get(feature.casefold(), "").split(". ")[0]
            refs = feature_ref(source, feature)
            side.append(
                f"**{feature.capitalize()}** could favor {source['name']}. "
                + (benefit + ". " if benefit else "")
                + f"Support in {other['name']} is unconfirmed. {refs} {other['feature_refs']}"
            )
        for label, points in (("Pros", pros), ("Cons", cons)):
            yield f"**{label} for {name}**"
            yield (
                "\n".join("- " + p for p in points)
                or "- No clear "
                + ("advantage" if label == "Pros" else "disadvantage")
                + " established by the available evidence."
            )
        if cheaper_name:
            verdict = f"Consider {cheaper_name} if the lower quoted price is decisive. Verify the compared offers cover your requirements."
            if trials:
                verdict += " For feature fit, " + " and ".join(trials) + "."
        elif trials:
            verdict = (
                "For a trial, "
                + " and ".join(trials)
                + ". Confirm equivalent support before switching."
            )
        else:
            verdict = "No clear winner. Verify matching prices and test the same required capability with both products."
        yield f"**Verdict for {buyer}** · {verdict}"
