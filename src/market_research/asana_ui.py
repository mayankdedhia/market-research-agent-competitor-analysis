"""Session-only review for the fixed public Asana discovery example."""

import time

import streamlit as st

from .asana import INDEX, REFERENCES, SNAPSHOT, rank_asana
from .live import KEYS, refresh_asana


def show_asana():
    state = st.session_state
    st.badge("Public research · Discovery only", color="blue")
    st.title("Asana alternatives")
    st.write("Project management for small software teams in the US")
    if "asana_result" in state and time.time() - state.asana_result[0] >= 86400:
        state.pop("asana_result")
        state.pop("asana_confirmed", None)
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
                state.pop("asana_confirmed", None)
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
        state.pop("asana_confirmed", None)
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
            value=domain in state.get("asana_confirmed", ()),
            key=f"pick-{stamp}-{domain}",
        )
    ]
    if state.get("asana_confirmed") != tuple(selected):
        state.pop("asana_confirmed", None)
    if st.button("Confirm shortlist", disabled=len(selected) != 3, type="primary"):
        state.asana_confirmed = result.choose(selected)
    if state.get("asana_confirmed"):
        st.success(
            "Confirmed for this session · " + " · ".join(options[d] for d in selected)
        )
    st.caption(
        "This selection does not create a report or change the Canvasport sample."
    )
