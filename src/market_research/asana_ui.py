"""Shortlist review for the fixed public Asana discovery example."""

import time
from collections import Counter
from typing import get_args

import streamlit as st

from .asana import INDEX, REFERENCES, SNAPSHOT, rank_asana
from .collection import BY_DOMAIN
from .evidence import critique
from .intake import OBJECTIVES, Chart, Display
from .live import KEYS, refresh_asana


def show_asana(service, dispatch):
    state = st.session_state
    st.badge("Public research · Asana", color="blue")
    st.title("Asana alternatives")
    st.write("Project management for small software teams in the US")
    if "asana_result" in state and time.time() - state.asana_result[0] >= 86400:
        state.pop("asana_result")
        st.info("The live search expired. Showing the dated example.")
    with st.expander("Run a new search"):
        st.write(
            "OpenRouter receives Asana, the Executive audience and public excerpts. Tavily, Context.dev and Exa receive the fixed scope above. No private notes are sent."
        )
        st.caption(
            "Up to eight model attempts reserve USD 0.08 from the shared $1 testing cap. Search credits are separate. Results stay in this session for up to 24 hours. A new search clears your selection."
        )
        with st.form("public_asana", clear_on_submit=True):
            consent = st.checkbox("I authorize this search and its charges.")
            start = st.form_submit_button("Search now")
        if start and not consent:
            st.warning("Confirm the charges before searching.")
        elif start:
            try:
                with st.spinner("Checking public sources…"):
                    mentions, providers = refresh_asana()
            except (
                OSError,
                RuntimeError,
                ValueError,
                TypeError,
                KeyError,
                ArithmeticError,
            ):
                st.error(
                    "Search failed. Check credentials, provider access and remaining budget. Previous results are unchanged."
                )
            else:
                state.asana_result = (time.time(), mentions, providers)
                st.rerun()
    stamp, mentions, providers = state.get("asana_result", (0, SNAPSHOT, tuple(KEYS)))
    label = (
        time.strftime("Live search · %d %b %Y %H:%M UTC", time.gmtime(stamp))
        if stamp
        else "Saved search · 30 Dec 2026"
    )
    missing = [name for name in KEYS if name not in providers]
    coverage = (
        "Partial coverage without " + ", ".join(missing)
        if missing
        else "All three providers"
    )
    st.caption(f"{label} · {', '.join(providers)} · {coverage}")
    with st.expander("Compare providers"):
        for provider in providers:
            found = [name for name, sources in mentions.items() if provider in sources]
            qualified = rank_asana({name: (provider,) for name in found}).ranked
            st.markdown(
                f"**{provider}** · {len(found)} mentions · {len(qualified)} qualifying matches"
            )
            st.text(", ".join(found) or "No supported names")
        st.caption(
            "Each provider was checked separately. A mention alone does not establish a product match."
        )
    if stamp and st.button("Return to saved search"):
        state.pop("asana_result")
        st.rerun()
    result = rank_asana(mentions)
    st.subheader("Review the matches")
    st.caption(
        "Fit judgments from 30 Dec 2026. A new search updates mentions only. Products need at least 3/4 for substitution and 7/10 overall."
    )
    if result.review:
        st.info(result.review)
    for candidate in result.ranked:
        fit = candidate.fit
        with st.container(border=True):
            st.markdown(f"**{fit.name}**　 {candidate.score}/10")
            st.write(fit.product_reason + " " + fit.buyer_reason)
            st.caption(
                f"Product {fit.substitution}/4 · Buyer {fit.buyer}/3 · Region {fit.geography}/2 · Independent source {len(candidate.sources) - 1}/1"
            )
            st.caption(
                f"{fit.region_reason} Found via {', '.join(candidate.providers)}."
            )
            links = [f"[Product page]({candidate.sources[0]})"]
            if len(candidate.sources) > 1:
                links.append(f"[Independent review]({candidate.sources[1]})")
            st.markdown(" · ".join(links))
    options = {c.fit.domain: c.fit.name for c in result.ranked}
    omitted = [
        n
        for n in mentions
        if n.casefold() not in INDEX or INDEX[n.casefold()].domain not in options
    ]
    if omitted:
        with st.expander("Other leads", expanded=False):
            for name in omitted:
                fit = INDEX.get(name.casefold())
                if fit:
                    st.markdown(f"[{fit.name}]({fit.official}) · {fit.buyer_reason}")
                    if fit.domain in REFERENCES:
                        st.markdown(
                            f"[Independent review]({REFERENCES[fit.domain][0]})"
                        )
                else:
                    st.text(f"{name} · Needs identity and evidence checks")
    if len(options) < 3:
        return
    st.subheader("Choose three products")
    st.caption(
        "Jira and Trello share a parent company. Select monday dev only if it is the Monday.com product you intend to compare."
    )
    selected = [
        domain
        for domain, name in options.items()
        if st.checkbox(
            name,
            key=f"pick-{stamp}-{domain}",
        )
    ]
    st.caption(
        "Confirming opens official pricing pages in an isolated session (Jira uses 10 users) and authorizes Tavily searches and targeted Exa or Context.dev follow-ups. These providers receive public product names and domains "
        "for up to 12 search attempts. OpenRouter receives public excerpts for up to six model "
        "attempts (USD 0.06 reserved against the shared $1 cap). Search credits are separate. "
        "Shortlists and drafts expire after 24 hours. Approved findings stay on this device."
    )
    with st.expander("Briefing options"):
        audience = st.selectbox("Primary reader", list(OBJECTIVES))
        stakeholders = st.multiselect(
            "Additional sections", [a for a in OBJECTIVES if a != audience]
        )
        baseline = st.selectbox(
            "Prior approved Asana brief",
            ["", *service.baselines("Asana")],
            format_func=lambda k: k[:8] or "None",
        )
        display = st.radio("Report display", get_args(Display), horizontal=True)
        charts = (
            st.multiselect("Requested charts", get_args(Chart))
            if display == "Choose charts"
            else ()
        )
    if st.button(
        "Confirm shortlist",
        disabled=len(selected) != 3 or (display == "Choose charts" and not charts),
        type="primary",
    ):
        dispatch(
            service.confirm_shortlist(
                result.choose(selected),
                audience=audience,
                stakeholders=stakeholders,
                baseline=baseline,
                display=display,
                charts=charts,
            )
        )


def show_coverage(profiles):
    rows = {
        BY_DOMAIN[domain].name: critique(profile)
        for domain, profile in profiles.items()
    }
    counts = Counter(status for row in rows.values() for status in row.values())
    st.subheader("Evidence coverage")
    st.caption(
        f"{counts['Cited']} of {sum(counts.values())} fields cited · {counts['Review']} need review · {counts['Missing']} missing"
    )
    labels = ["Competitor", "Pricing", "Features", "Positioning", "News"]
    headings = "".join(f"<strong>{label}</strong>" for label in labels)
    cells = ""
    for (name, row), profile in zip(rows.items(), profiles.values(), strict=True):
        cells += f"<strong>{name}</strong>"
        for field, status in row.items():
            rating = profile.get("confidence", {}).get(field)
            score = f"<br><b>{rating['score']}/3</b>" if rating else ""
            cells += f'<span class="{status.lower()}">{status}{score}</span>'
    # Only fixed catalog names and the critic's three status labels enter HTML.
    st.html(
        """<style>
    .evidence-grid {display:grid;grid-template-columns:1.15fr repeat(4,1fr);align-items:center;
        gap:4px;font-size:.92rem;margin-bottom:.4rem}
    .evidence-grid>* {padding:.55rem .35rem;text-align:center;border-radius:5px}
    .evidence-grid>*:nth-child(5n+1){text-align:left}
    .evidence-grid .cited{background:#d9f3e9;color:#105746}
    .evidence-grid .review{background:#ffedc8;color:#75460a}
    .evidence-grid .missing{background:#eef0f3;color:#485463}
    @media(max-width:540px){
        .evidence-grid{font-size:clamp(10px,2.8vw,13px);gap:2px;grid-template-columns:1.1fr 1fr 1fr 1.2fr 1fr}
        .evidence-grid>*{padding:.48rem 0;overflow-wrap:anywhere}
    }</style>"""
        + f'<div class="evidence-grid">{headings}{cells}</div>'
    )
    st.caption(
        "Cited excerpts match their sources. Check relevance and flagged pricing or language before approval."
    )
    if any(profile.get("confidence") for profile in profiles.values()):
        st.caption(
            "Evidence confidence · 0 missing · 1 needs review · 2 cited · 3 matching details on distinct pages. Pages may share a publisher."
        )
    with st.expander("Search and validation details"):
        for domain, profile in profiles.items():
            st.markdown(f"**{BY_DOMAIN[domain].name}**")
            events = profile.get("diagnostics") or profile["issues"]
            st.text("\n".join(events) or "No search diagnostics recorded for this run.")
