"""Review vendor identities and authorize one custom collection pass."""

import streamlit as st

from .custom_collection import (
    FIELDS,
    collect_custom,
    find_pages,
    products,
    query,
    vendors_for,
)
from .pricing import format_offer


def show_profiles(profiles):
    st.subheader("Collected evidence")
    st.caption(
        "Session only · Review the source passages before relying on them. Verification and custom exports are still planned."
    )
    for name, profile in profiles.items():
        with st.container(border=True):
            st.text(f"{name} · Checked {profile['observed']}")
            for issue in profile["issues"]:
                st.warning(issue)
            for field in ("Pricing", *FIELDS):
                st.markdown(f"**{field}**")
                rows = profile["support"].get(field, [])
                if not rows:
                    st.caption("Missing evidence")
                for row in rows:
                    for rate in row.get("offers", []):
                        st.text(format_offer(rate))
                        if rate["variant"] != rate["plan"]:
                            st.text("Variant · " + rate["variant"])
                    if field == "Pricing" and row["offers"][0]["billing"] == "one-time":
                        with st.expander("Vendor price data"):
                            st.code(row["quote"], language="json", wrap_lines=True)
                    else:
                        st.text(row["quote"])
                    st.link_button(
                        "Open source · " + (row.get("published") or row["provider"]),
                        row["url"],
                    )


def show_collection(approved, token):
    state = st.session_state
    names = products(approved)
    st.subheader("Confirm vendor pages")
    st.caption(
        "Use official product pages for physical items and pricing pages for subscriptions. Check the seller, region and variant. Leave a page blank for news only."
    )
    if "vendor_options" not in state:
        st.caption(
            "Optional lookup · Up to four searches using product names, market and geography via Tavily, Exa or Context.dev. Search credits apply."
        )
        if st.button("Find vendor pages", key="lookup_" + token):
            with st.spinner("Finding possible vendor pages…"):
                state.vendor_options = find_pages(approved)
    urls = []
    for i, name in enumerate(names):
        st.text(name)
        key = f"vendor_{token}_{i}_{name}"
        pages = state.get("vendor_options", {}).get(name, [])
        if pages:
            with st.expander(f"Review links for product {i + 1}"):
                for j, page in enumerate(pages):
                    st.text(page["title"])
                    st.text(page["url"])
                    left, right = st.columns(2)
                    left.link_button("Open page", page["url"])
                    if right.button("Use this page", key=f"pick_{key}_{j}"):
                        state[key] = page["url"]
        elif "vendor_options" in state:
            st.caption("No suggested page. Enter a vendor URL manually or leave blank.")
        if key not in state:
            state[key] = approved.spec.website if i == 0 else ""
        urls.append(
            st.text_input(
                f"Official URL {i + 1}",
                key=key,
            ).strip()
        )
    if state.get("collection_urls") != urls:
        state.pop("custom_profiles", None)
        state.collection_urls = urls
    try:
        vendors = vendors_for(approved, urls)
    except ValueError:
        st.warning(
            "Use distinct public HTTPS vendor domains, without credentials or fragments. Keep the target on its approved domain."
        )
        return
    if "custom_profiles" in state:
        show_profiles(state.custom_profiles)
        return
    with st.expander("Review public search queries"):
        for vendor in vendors:
            if vendor.url:
                st.code(query(approved.spec, vendor, "product"), language=None)
            st.code(query(approved.spec, vendor, "news"), language=None)
    st.caption(
        "Up to four direct vendor reads and eight searches via Tavily, Exa or Context.dev. Search credits apply. OpenRouter receives product names and search passages for up to four GPT-4.1 mini requests ($0.04 total model limit). No retries."
    )
    if st.button("Confirm pages and collect", type="primary", key="collect_" + token):
        try:
            with st.spinner("Collecting pricing, features, positioning and news…"):
                state.custom_profiles = collect_custom(approved, urls)
        except (ValueError, RuntimeError, ArithmeticError, OSError):
            st.error(
                "Collection unavailable. Check provider settings and the model budget."
            )
            return
        st.rerun()
