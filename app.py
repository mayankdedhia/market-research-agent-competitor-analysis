"""Run with uv run streamlit run app.py."""

import os
from pathlib import Path

import streamlit as st

from market_research import Research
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


def scope(service):
    st.title("Canvasport competitor research")
    st.write("Compare three fictional project management tools for US creative teams.")
    st.divider()
    left, right = st.columns([1.1, 1], gap="large")
    with left:
        st.subheader("Research plan")
        audience = st.selectbox("Who will read this brief?", list(ACTIONS))
        st.markdown(
            "Compare entry prices, features and positioning. Review launches from the 90 days ending **27 December 2026**."
        )
        st.caption("Suggested next step")
        st.write(ACTIONS[audience])
        st.caption(
            "This offline demo uses no APIs or credits. Confirming stores a local draft for up to 24 hours. Approved exports stay on this device."
        )
        if st.button("Confirm and start", type="primary"):
            open_run(service.start(audience, consent=True).run_id)
    with right, st.container(border=True):
        st.subheader("Entry plan prices")
        st.caption("Synthetic data · USD per user per month, billed annually")
        for rival in RIVALS:
            st.html(
                f'<div class="price"><span>{rival.name}</span><div><i style="display:block;width:{100 * rival.price / max(r.price for r in RIVALS)}%"></i></div><b>${rival.price}</b></div>'
            )
        st.divider()
        st.markdown("**Source preview**")
        st.write(
            "Three fictional product sheets and release logs. Each finding links to the matching record in the brief."
        )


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
