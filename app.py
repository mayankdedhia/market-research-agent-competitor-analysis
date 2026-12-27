"""Run with uv run streamlit run app.py."""

import os
import re
from pathlib import Path
from typing import get_args

import streamlit as st

from market_research import Research
from market_research.intake import OBJECTIVES, Chart, Display, PlanDraft
from market_research.reports import ACTIONS, RIVALS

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
            key = service.submit(plan, plan.confirmation)
            state.pop("private_notes", None)
            del state.plan
            open_run(key)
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
    st.markdown(draft.markdown)
    st.divider()
    st.subheader("Review your recommendation")
    edit = st.text_area(
        "Suggested next step", draft.action, key=f"{key}_{draft.version}", max_chars=400
    )
    changed = edit.strip() != draft.action
    if changed:
        st.caption("Apply your edits to preview the new version before approval.")
    with st.container(horizontal=True):
        if st.button("Apply revision", disabled=not changed or not edit.strip()):
            service.decide(draft, "revise", edit)
            st.rerun()
        if st.button(
            "Approve and save",
            type="primary",
            key=f"approve-{key}-{draft.digest}",
            disabled=changed,
        ):
            service.decide(draft, "approve")
            st.rerun()
        if st.button("Reject draft", key=f"reject-{key}-{draft.digest}"):
            service.decide(draft, "reject")
            open_run(None)


def main(service):
    pending, saved = service.pending(), service.saved()
    key = st.session_state.get("run")
    with st.sidebar:
        st.header("Research desk")
        if st.button("New research", width="stretch"):
            for name in ("plan", "request", "mode", "private_notes"):
                st.session_state.pop(name, None)
            open_run(None)
        for label, ids in [("Awaiting review", pending), ("Approved briefs", saved)]:
            st.subheader(label)
            if not ids:
                st.caption("None yet")
            for item in ids:
                audience = (
                    service.review(item).audience
                    if item in pending
                    else service.download(item).decode().split(" · ")[1]
                )
                if st.button(f"{audience} · {item[:6]}", key=item, width="stretch"):
                    open_run(item)
    st.badge("Offline demonstration · Synthetic data", color="green")
    if key in saved:
        body = service.download(key)
        st.download_button(
            "Download Markdown",
            body,
            f"canvasport-{key[:6]}.md",
            "text/markdown",
            type="primary",
        )
        st.markdown(body.decode())
    elif key in pending:
        review(service, key)
    else:
        scope(service)


with Research(os.getenv("RESEARCH_DIR", Path(__file__).parent / "storage")) as service:
    main(service)
