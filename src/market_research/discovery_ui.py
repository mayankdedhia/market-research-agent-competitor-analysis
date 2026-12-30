"""Session-only custom product review before collection."""

import streamlit as st

from .collection_ui import show_collection
from .live_discovery import (
    clarification,
    discover_live,
    india_offer,
    india_product,
    named_queries,
    public_scope,
    query_for,
    rank_matches,
    suggest,
)


def clear_collection():
    for name in ("vendor_options", "custom_profiles", "collection_urls"):
        st.session_state.pop(name, None)


def show_discovery(plan, pending):
    state = st.session_state
    spec = plan.spec
    token = plan.confirmation
    if state.get("discovery_token") != token:
        for name in ("discovery_review", "approved_shortlist", "identity_question"):
            state.pop(name, None)
        state.discovery_token = token
    if "approved_shortlist" not in state:
        clear_collection()
    st.subheader("Review product identity")
    st.caption(
        "Use Edit fields to enter details locally or request suggestions. Check the brand, product type, category and buyer before discovery."
    )
    with st.container(border=True):
        for key, value in public_scope(spec).items():
            label = {"kind": "Product type", "market": "Market / category"}.get(
                key, key.title()
            )
            st.text(f"{label} · {value}")
    if pending or spec.questions:
        return
    if issue := clarification(spec):
        st.info(issue)
        st.caption(
            "OpenRouter · GPT-4.1 mini · One request, up to $0.01. Only the product name and geography below are sent."
        )
        st.text(f"{spec.target} · {spec.geography}")
        if st.button("Suggest product details", key="suggest_" + token):
            try:
                updated, question = suggest(plan, token)
            except (ValueError, RuntimeError, ConnectionError, ArithmeticError):
                st.error(
                    "Suggestion unavailable. Check OpenRouter settings and budget or enter details manually."
                )
                return
            if question:
                state.identity_question = question
            else:
                state.plan = updated
                st.rerun()
        if state.get("identity_question"):
            st.text(state.identity_question)
        return
    st.subheader("Discover competitors")
    queries = named_queries(spec)
    if queries:
        st.caption(
            f"Check {len(queries)} named products separately using the first configured provider (Tavily, Exa or Context.dev). Each name uses up to one search. A separate market search looks for additional competitors."
        )
        st.code("\n".join(queries.values()), language=None)
        if (
            state.get("combined_query_token") != token
            and "approved_shortlist" not in state
        ):
            state.combined_query_token = token
            state.pop("discovery_review", None)
            state.pop("approved_shortlist", None)
            state.pop("choices_" + token, None)
            clear_collection()
    st.caption(
        "Tavily, Exa and Context.dev each receive the market query below once. Search credits apply. OpenRouter ranks the results using public scope and excerpts. Up to three GPT-4.1 mini calls ($0.03 total). No automatic retries."
    )
    st.code(query_for(spec), language=None)
    if "discovery_review" not in state:
        if not st.button(
            "Confirm scope and discover", type="primary", key="discover_" + token
        ):
            return
        try:
            with st.spinner(
                "Checking named products and finding alternatives…"
                if queries
                else "Finding and ranking alternatives…"
            ):
                state.discovery_review = discover_live(plan, token)
        except (ValueError, ConnectionError, RuntimeError, ArithmeticError):
            st.error(
                "Check the search provider keys."
                if queries
                else "Discovery unavailable. Check provider settings and the OpenRouter budget."
            )
            return
    review = state.discovery_review
    # Existing sessions can still hold a shortlist ranked under the old rules.
    if india_product(spec):
        evidence = [item for match in review.ranked for item in match.evidence]
        if any(not india_offer(item) for item in evidence):
            review = rank_matches(spec, evidence, review.warnings)
            state.discovery_review = review
            state.pop("choices_" + token, None)
            state.pop("approved_shortlist", None)
            clear_collection()
    for warning in review.warnings:
        st.warning(warning)
    st.subheader("Review alternatives")
    if queries:
        st.caption(
            "Verified names appear first in your order. You can replace any selection with a market result before approving three."
        )
    st.caption(
        "Market scores are estimates · Product fit 4, buyer fit 3, regional evidence 2, additional source 1. Verify availability and citations before approving."
    )
    if india_product(spec):
        st.caption(
            "An Indian price, sale or delivery citation qualifies a product. On Amazon.in, “Add to Cart” or “In stock” also qualifies without a quantity. Check delivery for your PIN code."
        )
    names = [m.name for m in review.ranked]
    selected = []
    if len(names) < 3:
        st.warning(
            f"{len(names)} of 3 required competitors qualified. Approval needs three distinct matches. "
            "In Edit fields, check Market, Buyer and Exclusions or add names under Rival candidates to verify. "
            "Then use Confirm scope and discover. Another search uses credits."
        )
    else:
        tied = (
            len(names) > 3
            and not review.ranked[2].requested_name
            and review.ranked[2].score == review.ranked[3].score
        )
        if tied:
            st.info("Third and fourth place tie. Choose three alternatives.")
        selected = st.multiselect(
            "Competitors to approve",
            names,
            default=[] if tied else names[:3],
            max_selections=3,
            key="choices_" + token,
        )
        approved = state.get("approved_shortlist")
        if approved and selected != [m.name for m in approved.rivals]:
            state.pop("approved_shortlist")
            clear_collection()
        st.caption(
            f"{len(selected)} of 3 selected from {len(names)} qualifying matches. Review their sources below before approving."
        )
    if st.button(
        "Approve three competitors",
        disabled=len(selected) != 3,
        key="approve_" + token,
        type="primary",
    ):
        state.approved_shortlist = review.approve(selected)
    if "approved_shortlist" in state:
        st.success("Shortlist approved for this session.")
        show_collection(state.approved_shortlist, token, session_id=plan.session_id)
    if names:
        st.subheader("Selection evidence")
    for i, m in enumerate(review.ranked, 1):
        with st.container(border=True):
            label = (
                "Your candidate"
                if m.requested_name
                else f"Market search · {m.score}/10"
            )
            st.text(f"{i}. {m.name} · {label}")
            for e in m.evidence:
                st.text(e.assessment.reason)
                st.text(f"“{e.assessment.quote}”")
                st.link_button(f"Open {e.provider} source", str(e.page.url))
    if st.button("Reset for another search"):
        state.plan = plan.edit()
        st.rerun()
