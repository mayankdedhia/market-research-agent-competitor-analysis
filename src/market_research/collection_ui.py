"""Review vendor identities, retry limits and checked evidence."""

import httpx
import streamlit as st

from .alternatives import eligible, find_alternative, replace_rival
from .custom_collection import (
    FIELDS,
    collect_custom,
    find_pages,
    price_sources,
    products,
    query,
)
from .live_discovery import india_product
from .pricing import format_offer
from .vendor_prices import amazon_search_url


def show_citation(row):
    for rate in row.get("offers", []):
        st.text(format_offer(rate))
        if rate["variant"] != rate["plan"]:
            st.text("Variant · " + rate["variant"])
    if row.get("offers") and row["offers"][0]["billing"] == "one-time":
        with st.expander("Vendor price data"):
            st.code(row["quote"], language="json", wrap_lines=True)
    else:
        st.text(row["quote"])
    st.link_button(
        "Open source · " + (row.get("published") or row["provider"]), row["url"]
    )
    if proof := row.get("inclusion"):
        st.text(proof["quote"])
        st.link_button("Verify product inclusion", proof["url"])


def show_profiles(profiles):
    st.subheader("Collected evidence")
    st.caption(
        "Supported means the cited passage or vendor offer passed local checks. Review meaning and availability before relying on it. Results stay in this session."
    )
    for name, profile in profiles.items():
        with st.container(border=True):
            st.text(f"{name} · Checked {profile['observed']}")
            if profile.get("retried"):
                st.caption("Retried once · " + ", ".join(profile["retried"]))
            for issue in profile["issues"]:
                st.warning(issue)
            for field in (
                "Pricing",
                "Core features",
                "Limitations",
                "Positioning",
                "Recent news",
            ):
                rows = profile["support"].get(field, [])
                status = profile["status"].get(
                    field, "Supported" if rows else "Missing"
                )
                label = {
                    "Positioning": "Target audience",
                    "Recent news": "Recent developments (optional)",
                }.get(field, field)
                st.markdown(f"**{label}** · {status}")
                if status == "Missing" and not (
                    field == "Pricing" and profile.get("unavailable_prices")
                ):
                    st.caption("No qualifying evidence found.")
                for row in rows:
                    if field == "Pricing":
                        st.caption(row["provider"])
                    show_citation(row)
                if field == "Pricing" and profile.get("unavailable_prices"):
                    st.caption(
                        "Sold out · Listed price only, excluded from comparisons"
                    )
                    for row in profile["unavailable_prices"]:
                        show_citation(row)
                if disputed := profile["conflicts"].get(field):
                    st.warning(
                        "These entries disagree. They are excluded from supported evidence."
                    )
                    for row in disputed:
                        show_citation(row)
            if profile.get("diagnostics"):
                with st.expander("Review checks and rejected evidence"):
                    for entry in profile["diagnostics"]:
                        st.text(entry)


def show_collection(approved, token, saved=None, *, session_id=None):
    state = st.session_state
    prefix = f"refresh_{token}_" if saved else ""
    options, collected, confirmed = (
        prefix + k for k in ("vendor_options", "custom_profiles", "collection_urls")
    )
    names = products(approved)
    # Streamlit removes widget values when the form is hidden. Keep edits by
    # product across rediscovery, reordering and retry, including explicit blanks.
    scope = (session_id or token, approved.spec.target, approved.spec.website)
    edits = state.setdefault("vendor_url_edits", {}).setdefault(scope, {})
    st.subheader("Confirm vendor pages")
    st.caption(
        "Use official product pages for physical items and pricing pages for subscriptions. Check the seller, region and variant. Leave a page blank for news only."
    )
    if options not in state:
        st.caption(
            f"Optional lookup · Up to {len(names)} searches using product names, target domain, market and geography via Tavily, Exa or Context.dev. Search credits apply."
        )
        if st.button("Find vendor pages", key="lookup_" + token):
            with st.spinner("Finding possible vendor pages…"):
                state[options] = find_pages(approved)
    urls = []
    for i, name in enumerate(names):
        st.text(name)
        key = f"vendor_{token}_{i}_{name}"
        pages = state.get(options, {}).get(name, [])
        if pages:
            with st.expander(f"Review links for product {i + 1}"):
                for j, page in enumerate(pages):
                    st.text(page["title"])
                    st.text(page["url"])
                    left, right = st.columns(2)
                    left.link_button("Open page", page["url"])
                    if right.button("Use this page", key=f"pick_{key}_{j}"):
                        state[key] = page["url"]
        elif options in state:
            st.caption("No suggested page. Enter a vendor URL manually or leave blank.")
        if key not in state:
            default = (
                saved[name]["website"]
                if saved
                else (approved.spec.website if i == 0 else "")
            )
            state[key] = edits.get(name, default)
        urls.append(
            st.text_input(
                f"Official URL {i + 1}",
                key=key,
            ).strip()
        )
        edits[name] = urls[-1]
        if (
            approved.spec.kind == "Physical product"
            and urls[-1]
            and urls[-1].rstrip("/").count("/") == 2
        ):
            st.caption(
                "This looks like a homepage. Use the exact product page for pricing and features."
            )
    extras = {}
    if india_product(approved.spec):
        with st.expander("Amazon.in prices · Optional"):
            st.caption(
                "Paste product links to compare Amazon.in with official prices. Each link adds one page read per pass. The app checks the selected ASIN and product name."
            )
            for i, name in enumerate(names):
                link_key = f"amazon_{token}_{i}_{name}"
                if link_key not in state:
                    default = saved[name].get("amazon_url", "") if saved else ""
                    state[link_key] = edits.get(("amazon", name), default)
                link = st.text_input(f"Amazon.in · {name}", key=link_key).strip()
                edits[("amazon", name)] = link
                if link:
                    extras[name] = link
    if state.get(confirmed) != (urls, extras):
        state.pop(collected, None)
        state[confirmed] = (urls, extras)
    try:
        vendors, marketplace = price_sources(approved, urls, extras)
    except ValueError:
        st.warning(
            "Use distinct HTTPS vendor domains and direct Amazon.in product links. Keep the official target on its approved domain."
        )
        return
    homepages = (
        sum(v.url.rstrip("/").count("/") == 2 for v in vendors)
        if approved.spec.kind == "Physical product"
        else 0
    )
    if homepages:
        st.caption(
            "For a homepage without a price, collection will check one product page if the site links to exactly one same-site /products/ path."
        )
    if collected in state:
        show_profiles(state[collected])
        return state[collected]
    if any(not v.url and v.name not in marketplace for v in vendors):
        st.info(
            "News only until you add a product URL for "
            + ", ".join(
                v.name for v in vendors if not v.url and v.name not in marketplace
            )
        )
    retry = st.checkbox(
        "Allow one retry for missing or conflicting fields", key="retry_" + token
    )
    candidates = [
        v.name
        for v in vendors
        if india_product(approved.spec) and v.url and v.name not in marketplace
    ]
    search_amazon = bool(candidates) and st.checkbox(
        "Check Amazon.in when the official price is missing or sold out",
        value=True,
        key="amazon_fallback_" + token,
        help="Search Amazon.in once per missing product, then check the matching product page. Direct Amazon.in links take priority.",
    )
    with st.expander("Review public search queries"):
        if search_amazon:
            for name in candidates:
                st.code(amazon_search_url(name), language=None)
        for vendor in vendors:
            if vendor.url:
                st.code(query(approved.spec, vendor, "product"), language=None)
            st.code(query(approved.spec, vendor, "news"), language=None)
            if retry:
                if vendor.url:
                    for fields in (FIELDS[:1], FIELDS[1:2], FIELDS[:2]):
                        st.code(
                            query(approved.spec, vendor, "product", fields),
                            language=None,
                        )
                st.code(query(approved.spec, vendor, "news", FIELDS), language=None)
    limit = len(vendors) * (2 if retry else 1)
    reads = (sum(bool(v.url) for v in vendors) + len(marketplace) + homepages) * (
        2 if retry else 1
    )
    if search_amazon:
        reads += 2 * len(candidates)
        st.caption(
            "The page limit includes up to one Amazon.in search and one product page per missing price, even with retry enabled."
        )
    st.caption(
        f"Up to {reads} direct page reads and {limit * 2} searches via Tavily, Exa or Context.dev. Search credits apply. OpenRouter receives product names, confirmed product page excerpts and search passages for up to {limit} GPT-4.1 mini requests (${limit / 100:.2f} total model limit). The shared model budget also applies."
    )
    if st.button(
        "Confirm pages and collect", type="primary", key=f"collect_{token}_{retry}"
    ):
        try:
            with st.spinner(
                "Checking prices, features, limits, audiences and updates…"
            ):
                options = {}
                if search_amazon:
                    options["search_amazon"] = True
                if extras:
                    options["amazon_urls"] = extras
                if homepages:
                    options["resolve_homepages"] = True
                state[collected] = collect_custom(
                    approved, urls, retry=retry, **options
                )
        except (ValueError, RuntimeError, ArithmeticError, OSError):
            st.error(
                "Collection unavailable. Check provider settings and the model budget."
            )
            return
        st.rerun()


def show_alternatives(approved, profiles, token):
    """Return a new comparison only after an explicit replacement click."""
    for old in eligible(approved, profiles):
        key = f"alternative_{token}_{old}"
        context = tuple(
            (name, p.get("website"), p.get("amazon_url"), p.get("observed"))
            for name, p in profiles.items()
        )
        with st.expander(f"Missing price · Find another model for {old}"):
            st.caption(
                "Search Amazon.in for the same brand and category. This reads one search page and up to two listings. No model credits are used."
            )
            if st.button("Find same-brand alternative", key="find_" + key):
                st.session_state.pop(key, None)
                try:
                    with st.spinner("Checking model, availability and price…"):
                        st.session_state[key] = (
                            context,
                            find_alternative(approved, profiles, old),
                        )
                except (ValueError, OSError, httpx.HTTPError, RecursionError):
                    st.warning("Could not verify Amazon.in listings. Try again later.")
            if key not in st.session_state:
                continue
            previous, alt = st.session_state[key]
            if previous != context:
                st.session_state.pop(key)
                continue
            if not alt:
                st.info("No matching, available alternative verified.")
                continue
            st.text(alt["name"])
            st.text(alt["selection"]["title"])
            show_citation(alt["support"]["Pricing"][0])
            st.caption(
                "This creates a separate draft using the new listing’s price and any verified features. Audience and news searches are skipped. Other products stay unchanged."
            )
            if st.button("Approve replacement and create draft", key="replace_" + key):
                return replace_rival(approved, profiles, old, alt)
    return None
