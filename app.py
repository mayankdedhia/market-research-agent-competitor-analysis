"""Run with uv run streamlit run app.py."""

import os
import re
from datetime import datetime
from pathlib import Path
from typing import get_args

import streamlit as st

from market_research import Research
from market_research.asana_ui import show_asana, show_coverage
from market_research.collection import BY_DOMAIN
from market_research.discovery_sample import replay
from market_research.intake import OBJECTIVES, Chart, Display, PlanDraft
from market_research.reports import ACTIONS, RIVALS
from market_research.worker import Workers

st.set_page_config(page_title="Canvasport · Competitor research", layout="wide")
st.html("""<style>
.block-container {max-width:1120px;padding-top:3.5rem}
h1 {font-family:Georgia,serif!important;font-weight:normal!important;letter-spacing:-.035em}
.price {display:grid;grid-template-columns:7rem 1fr 2rem;align-items:center;gap:.7rem;margin:1.35rem 0}
.price i {background:#14776b;height:12px;border-radius:0 3px 3px 0}
.price div {background:#dceae6}
@media (max-width: 720px) {
  .block-container table, .block-container tbody {display:block;width:100%}
  .block-container thead {position:absolute;clip-path:inset(50%);width:1px;height:1px;overflow:hidden}
  .block-container tbody tr {display:block;margin-bottom:1rem;border:1px solid #c4d7d3}
  .block-container table tbody td {display:block;text-align:left!important;border:none;padding:.45rem .75rem}
  .block-container td:first-child {background:#edf3f1;font-weight:700}
  .block-container td::before {display:block;font-size:.85rem;color:#35625f;font-weight:600}
  .block-container td:nth-child(2)::before {content:"USD per user per month"}
  .block-container td:nth-child(3)::before {content:"Core features"}
  .block-container td:nth-child(4)::before {content:"Positioning"}
  .block-container td:nth-child(5)::before {content:"News in the last 90 days"}
}
</style>""")


DIRECTORY = Path(os.getenv("RESEARCH_DIR", Path(__file__).parent / "storage"))
SLOTS = int(os.getenv("RESEARCH_SLOTS", "3"))


@st.cache_resource(on_release=lambda pool: pool.close())
def worker_pool(directory, slots):
    return Workers(directory, slots)


def dispatch(key):
    worker_pool(DIRECTORY, SLOTS).wake.set()
    open_run(key)


def open_run(key):
    st.session_state.run = key
    st.rerun()


def update_field(name):
    state = st.session_state
    state.plan = state.plan.edit(**{name: state["field_" + name]})


def field_input(plan, name, label, widget=st.text_input, **kwargs):
    key = "field_" + name
    value = getattr(plan.spec, name)
    st.session_state[key] = list(value) if isinstance(value, tuple) else value
    widget(
        label,
        key=key,
        on_change=update_field,
        args=(name,),
        help=plan.origin(name),
        **kwargs,
    )


def edit_fields(plan, saved):
    with st.container(border=True):
        left, right = st.columns(2)
        with left:
            field_input(plan, "target", "Company or product")
            field_input(plan, "market", "Market")
            field_input(plan, "geography", "Geography")
            field_input(plan, "focus", "Comparison focus")
            field_input(plan, "title", "Report title")
        with right:
            field_input(plan, "website", "Website (optional)")
            field_input(plan, "buyer", "Buyer")
            field_input(plan, "objective", "Objective")
            field_input(plan, "days", "News period in days", st.number_input, step=1)
            field_input(
                plan,
                "stakeholders",
                "Additional stakeholders",
                st.multiselect,
                options=list(ACTIONS),
            )
        field_input(plan, "rivals", "Rival candidates to verify (comma-separated)")
        field_input(plan, "exclusions", "Exclusions (comma-separated)")
        field_input(plan, "instructions", "Public instructions")
        field_input(
            plan,
            "baseline",
            "Prior approved brief",
            st.selectbox,
            options=["", *saved],
            format_func=lambda k: k[:8] or "None",
        )
        st.text_area("Private notes · session only", key="private_notes")


def edit_statement(plan):
    text = st.text_area(
        "Keep the sentence structure and edit the details.",
        plan.spec.statement,
        height=180,
        key=f"statement_{plan.session_id}_{plan.revision}",
    )
    if text == plan.spec.statement:
        return False
    try:
        changes = plan.statement_changes(text)
        conflicts = [k for k in changes if plan.origin(k) != "Suggested"]
        if conflicts:
            st.warning(
                "Replace explicit fields or keep the current values? "
                + ", ".join(conflicts)
            )
        if st.button("Use statement changes"):
            st.session_state.plan = plan.edit(**changes)
            st.rerun()
    except ValueError as exc:
        st.warning(str(exc))
    if st.button("Keep current fields"):
        st.session_state.plan = plan.edit()
        st.rerun()
    return True


def scope(service):
    state = st.session_state
    if "private_notes" in state:
        # Preserve the session widget value while the form is hidden.
        state.private_notes = state.private_notes
    st.title("Plan a competitor brief")
    if "plan" not in state:
        state.plan = PlanDraft.propose("Canvasport")
    plan = state.plan
    statement_key = f"statement_{plan.session_id}_{plan.revision}"
    unresolved = state.get(statement_key, plan.spec.statement) != plan.spec.statement
    query = st.text_input(
        "What would you like to research?",
        value=plan.query,
        key="request",
        disabled=unresolved,
        placeholder="Slack in India for founders, exclude Teams, last 30 days",
    )
    if query != plan.query:
        st.caption(
            "A new request replaces the current plan. Use Edit fields to refine it."
        )
        if st.button("Propose new plan"):
            state.pop("private_notes", None)
            state.plan = PlanDraft.propose(query)
            st.rerun()
        return
    mode = st.radio(
        "Plan editor",
        ["Preview", "Use a form · Edit fields", "Edit statement"],
        horizontal=True,
        label_visibility="collapsed",
        key="mode",
        disabled=unresolved,
    )
    spec = plan.spec
    # Render the user-supplied title literally, including Markdown image links.
    st.subheader(re.sub(r"([^\w\s])", r"\\\1", spec.title) or "Research plan")
    st.text(spec.statement)
    for origin in ("Provided", "Suggested", "Edited"):
        names = [
            k.replace("_", " ")
            for k, v in spec.model_dump().items()
            if (v or k in plan.edited) and plan.origin(k) == origin
        ]
        if names:
            st.caption(origin + " · " + ", ".join(names))
    for question in spec.questions:
        st.warning(question)
    pending = False
    if mode.startswith("Use"):
        edit_fields(plan, service.saved())
    elif mode == "Edit statement":
        pending = edit_statement(plan)
    st.divider()
    left, right = st.columns([1.1, 1], gap="large")
    with left:
        st.subheader("Confirm the scope")
        field_input(
            plan,
            "audience",
            "Who will read this brief?",
            st.selectbox,
            options=list(OBJECTIVES),
            disabled=pending,
        )
        field_input(
            plan,
            "display",
            "Report display",
            st.radio,
            options=get_args(Display),
            horizontal=True,
            disabled=pending,
        )
        if spec.display == "Choose charts":
            field_input(
                plan,
                "charts",
                "Requested charts",
                st.multiselect,
                options=get_args(Chart),
                disabled=pending,
            )
        for name in ("website", "rivals", "stakeholders", "instructions", "baseline"):
            value = getattr(spec, name)
            if value:
                st.text(
                    f"{name.title()} · "
                    + (", ".join(value) if isinstance(value, tuple) else value)
                )
        st.caption(
            "No public queries or external providers. Estimated time under 1 minute. Cost and spending cap $0. Local review expires in 24 hours. Approved briefs and scopes stay on this device."
        )
        st.caption(
            "Outline · Key finding, three-rival comparison, recommendation and linked evidence. Saving requires separate approval."
        )
        if st.button(
            "Confirm and start",
            type="primary",
            disabled=pending or bool(spec.questions),
            key=plan.confirmation,
        ):
            key = service.enqueue(plan, plan.confirmation)
            state.pop("private_notes", None)
            del state.plan
            dispatch(key)
    with right, st.container(border=True):
        st.subheader("Canvasport sample")
        st.write(
            "Only the primary reader changes this fixed US example. Other scope and display choices are recorded for future research."
        )
        st.caption("Synthetic data · USD per user per month, billed annually")
        for rival in RIVALS:
            if spec.display == "Automatic" or "Price bars" in spec.charts:
                st.html(
                    f'<div class="price"><span>{rival.name}</span><div><i style="display:block;width:{100 * rival.price / max(r.price for r in RIVALS)}%"></i></div><b>${rival.price}</b></div>'
                )
            else:
                st.text(f"{rival.name} · ${rival.price}")
        st.caption("Suggested next step")
        st.write(ACTIONS[spec.audience])


def review(service, key):
    draft = service.review(key)
    if profiles := service.profiles(key):
        show_coverage(profiles)
    st.markdown(draft.markdown)
    st.divider()
    domains = None if service.progress(key) else sample_selection(draft, key)
    st.subheader("Review your recommendation")
    edit = st.text_area(
        "Suggested next step", draft.action, key=f"{key}_{draft.version}", max_chars=400
    )
    changed = edit.strip() != draft.action or (
        domains is not None and domains != draft.domains
    )
    if changed:
        st.caption("Apply your edits to preview the new version before approval.")
    with st.container(horizontal=True):
        if st.button(
            "Apply revision",
            key=f"revise-{key}-{draft.digest}",
            disabled=not changed or not edit.strip(),
        ):
            service.respond(draft, "revise", edit, domains=domains)
            dispatch(key)
        if st.button(
            "Approve and save",
            type="primary",
            key=f"approve-{key}-{draft.digest}",
            disabled=changed,
        ):
            service.respond(draft, "approve")
            dispatch(key)
        if st.button("Reject draft", key=f"reject-{key}-{draft.digest}"):
            service.respond(draft, "reject")
            dispatch(None)


def sample_selection(draft, key):
    shortlist = replay()
    options = {c.fit.domain: c.fit.name for c in shortlist.ranked}
    st.subheader("Review the shortlist")
    st.caption(
        "Choose three of four fictional products for the Canvasport sample. Scores measure fit for US creative teams."
    )
    with st.expander("See scores and selection evidence"):
        for candidate in shortlist.ranked:
            fit = candidate.fit
            st.markdown(f"**{fit.name} · {candidate.score}/10**")
            st.write(
                f"Product {fit.substitution}/4 · {fit.product_reason}. Buyer {fit.buyer}/3 · {fit.buyer_reason}. Region {fit.geography}/2 · {fit.region_reason}. Independent source {len(candidate.sources) - 1}/1."
            )
            st.caption(
                "Synthetic sources · "
                + " · ".join(f"`{source}`" for source in candidate.sources)
            )
    omitted = next(domain for domain in options if domain not in draft.domains)
    exclude = st.radio(
        "Leave out of the brief",
        list(options),
        horizontal=True,
        index=list(options).index(omitted),
        format_func=options.get,
        key=f"omit-{key}-{draft.version}",
    )
    domains = tuple(domain for domain in options if domain != exclude)
    st.caption("Selected · " + " · ".join(options[d] for d in domains))
    return domains


STAGES = {
    "queued": "Queued",
    "running": "Checking sample records",
    "review": "Awaiting review",
    "cancelled": "Cancelled",
    "failed": "Stopped",
}


def request_card(service, job, position=0):
    key, status = job["id"], job["status"]
    spec = service.scope(key)
    with st.container(border=True):
        progress = service.progress(key)
        stage = (
            "Researching competitors"
            if progress and status == "running"
            else STAGES[status]
        )
        if status == "queued":
            stage += f" · #{position}"
        if status == "running" and job["completed"] == 3:
            stage = "Updating review"
        st.badge(stage, color="green" if status == "review" else "gray")
        if spec:
            st.text(f"{spec.target} · {spec.geography} · {spec.audience}")
        expires = datetime.fromtimestamp(job["expires"]).strftime("%d %b %H:%M")
        if progress:
            st.caption(
                f"{key[:8]} · {job['completed']}/3 competitors · Expires {expires}"
            )
            for domain, step in progress.items():
                st.write(f"**{BY_DOMAIN[domain].name}** · {step.capitalize()}")
        else:
            st.caption(
                f"{key[:8]} · {job['completed']}/3 sample records · {job['seconds']:.1f}s active · $0 spent · Expires {expires}"
            )
        with st.container(horizontal=True):
            if status == "review" and st.button("Review brief", key="open-" + key):
                open_run(key)
            if status == "failed" and st.button(
                "Retry", key="retry-" + key, disabled=job["seconds"] >= 600
            ):
                service.retry(key)
                dispatch(key)
            if status != "cancelled" and st.button(
                "Cancel request", key="cancel-" + key
            ):
                service.cancel(key)
                open_run("dashboard")


def dashboard(service, jobs, saved):
    st.title("Research dashboard")
    running = sum(j["status"] == "running" for j in jobs)
    queued = sum(j["status"] == "queued" for j in jobs)
    reviews = sum(j["status"] == "review" for j in jobs)
    st.caption(
        f"{running} of {SLOTS} active · {queued} queued · {reviews} awaiting review"
    )
    if not jobs:
        st.info("No open requests. Confirm a plan to start a Canvasport sample.")
    position = 0
    for job in jobs:
        if job["status"] == "queued":
            position += 1
        request_card(service, job, position)
    st.subheader("Approved briefs")
    if not saved:
        st.caption("Approved samples will appear here.")
    for item in saved:
        spec = service.scope(item)
        if spec:
            st.text(f"{spec.target} · {spec.geography} · {spec.audience}")
        if st.button(
            f"Open Asana · {item[:8]}"
            if service.progress(item)
            else f"Open sample · {item[:8]}",
            key="saved-" + item,
        ):
            open_run(item)
    if st.button("Plan a brief", type="primary"):
        open_run(None)


@st.fragment(run_every=1)
def watch(snapshot):
    # Fragment reruns outlive the service connection used by the full page.
    with Research(DIRECTORY, slots=SLOTS) as desk:
        if job_snapshot(desk, desk.jobs()) != snapshot:
            st.rerun()


def job_snapshot(service, jobs):
    return [
        (j["id"], j["status"], j["completed"], service.progress(j["id"])) for j in jobs
    ]


def main(service):
    jobs, saved = service.jobs(), service.saved()
    pending = [j["id"] for j in jobs if j["status"] == "review"]
    key = st.session_state.get("run")
    with st.sidebar:
        st.header("Research desk")
        if st.button("New research", width="stretch"):
            for name in ("plan", "request", "mode", "private_notes"):
                st.session_state.pop(name, None)
            open_run(None)
        if st.button("Dashboard", width="stretch"):
            open_run("dashboard")
        if st.button("Asana discovery", width="stretch"):
            open_run("asana")
        for label, ids in [("Awaiting review", pending), ("Approved briefs", saved)]:
            st.subheader(label)
            if not ids:
                st.caption("None yet")
            for item in ids:
                spec = service.scope(item)
                label = spec.audience if spec else "Canvasport"
                if service.progress(item):
                    label = "Asana"
                if st.button(
                    f"{label} · {item[:6]}",
                    key=item,
                    width="stretch",
                ):
                    open_run(item)
    if key == "dashboard" or any(j["status"] in ("queued", "running") for j in jobs):
        watch(job_snapshot(service, jobs))
    if key == "asana":
        show_asana(service, dispatch)
        return
    public = bool(key and service.progress(key))
    if public:
        st.badge("Public research · Asana", color="blue")
    elif key != "dashboard" or not any(
        service.progress(k) for k in [*saved, *(j["id"] for j in jobs)]
    ):
        st.badge("Offline demonstration · Synthetic data", color="green")
    if key == "dashboard":
        dashboard(service, jobs, saved)
    elif key in saved:
        body = service.download(key)
        st.download_button(
            "Download Markdown",
            body,
            f"asana-{key[:8]}.md" if public else f"canvasport-{key[:6]}.md",
            "text/markdown",
            type="primary",
        )
        if public:
            show_coverage(service.profiles(key))
        st.markdown(body.decode())
    elif key in pending:
        review(service, key)
    elif key:
        st.title("Request progress")
        for job in jobs:
            if job["id"] == key:
                queued = [j["id"] for j in jobs if j["status"] == "queued"]
                request_card(
                    service, job, queued.index(key) + 1 if key in queued else 0
                )
                break
        else:
            st.info("This request has closed or expired.")
        if st.button("All requests"):
            open_run("dashboard")
    else:
        scope(service)


with Research(DIRECTORY, slots=SLOTS) as service:
    # Streamlit can reload imported modules while retaining the cached pool.
    # Release its old threads before letting a new worker claim a request.
    pool = worker_pool(DIRECTORY, SLOTS)
    if getattr(pool, "research_class", None) is not Research:
        worker_pool.clear(DIRECTORY, SLOTS)
        worker_pool(DIRECTORY, SLOTS)
    try:
        main(service)
    except ValueError as exc:
        st.warning(str(exc))
        if st.button("Reload dashboard"):
            open_run("dashboard")
