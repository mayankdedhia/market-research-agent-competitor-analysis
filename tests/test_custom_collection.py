import json
from datetime import UTC, date, datetime, timedelta
from threading import Barrier

import pytest
from pydantic import HttpUrl

from market_research import collection, evidence
from market_research import custom_collection as custom
from market_research import vendor_prices as vendor
from market_research.intake import PlanDraft
from market_research.live_discovery import Assessment, Evidence, Match, Review
from market_research.pricing import monthly_amount
from market_research.providers import Page

TODAY = date(2026, 12, 30)
URLS = [f"https://{n}.example/buy" for n in ["target", "aster", "beacon", "cedar"]]


def approved(kind="Physical product"):
    spec = PlanDraft.propose(
        "Eylys Eye Massager in India"
        if kind == "Physical product"
        else "Nimbus in India",
        kind=kind,
        brand="Eylys" if kind == "Physical product" else "Nimbus",
        market="massagers" if kind == "Physical product" else "workflow",
        buyer="adults",
        days=7,
        instructions="private",
    ).spec
    names = ["Aster", "Beacon", "Cedar"]
    ranked = []
    for name in names:
        assessment = Assessment(
            name=name,
            source=1,
            quote=name + " in India",
            reason="Fit",
            product=4,
            buyer=3,
            region=2,
        )
        ranked.append(
            Match(
                (
                    Evidence(
                        "Exa",
                        Page(HttpUrl("https://directory.example"), name, ""),
                        assessment,
                    ),
                )
            )
        )
    return Review(spec, tuple(ranked), ()).approve(names)


def physical(name, **changes):
    data = {
        "@type": "Product",
        "name": name,
        "sku": "black",
        "offers": {
            "@type": "Offer",
            "price": 2999,
            "priceCurrency": "INR",
            "availability": "https://schema.org/InStock",
        }
        | changes,
    }
    return (
        f'<script type="application/ld+json">{json.dumps({"@graph": [data]})}</script>'
    )


def test_physical_variants():
    name = "Eylys Eye Massager"
    html = (
        physical(name)
        + physical(name, price=2750, sku="blue")
        + physical(name, priceValidUntil="2025-12-31")
        + physical(name, availability="OutOfStock")
        + physical("Other")
        + physical(name, priceCurrency="")
        + physical(name, price=0)
        + physical(name, priceSpecification={"billingDuration": "P1M"})
    )
    rows = vendor.price_records(name, "Physical product", URLS[0], TODAY, html)
    assert len(rows) == 2
    assert rows[0]["url"] == URLS[0] and rows[0]["observed"] == str(TODAY)
    assert rows[0]["offers"][0] == {
        "plan": name,
        "variant": "black",
        "amount": "2999",
        "currency": "INR",
        "unit": "item",
        "period": None,
        "billing": "one-time",
    }
    assert rows[1]["offers"][0]["variant"] == "blue"
    with pytest.raises(ValueError, match="monthly equivalent"):
        monthly_amount(rows[0]["offers"][0])


def test_subscription_cards():
    html = """<title>Nimbus pricing</title>
    <article><h3>Gold</h3>₹1,299 per seat per month billed annually</article>
    <article><h3>Silver</h3>USD 20 per user per month billed monthly</article>
    <article><h3>Missing billing</h3>USD 15 per user per month</article>
    <article><h3>Missing currency</h3>$10 per seat per month billed annually</article>"""
    rows = vendor.price_records("Nimbus", "SaaS subscription", URLS[0], TODAY, html)
    assert [
        (p["plan"], p["currency"], p["amount"], p["unit"], p["period"], p["billing"])
        for row in rows
        for p in row["offers"]
    ] == [
        ("Gold", "INR", "1299", "seat", "month", "annual"),
        ("Silver", "USD", "20", "user", "month", "monthly"),
    ]
    assert not vendor.price_records("Other", "SaaS subscription", URLS[0], TODAY, html)


@pytest.mark.parametrize(
    "bad",
    [
        "http://test.example",
        "https://user:pass@test.example",
        "https://test.example:8443",
        "https://localhost",
    ],
)
def test_reject_urls(bad):
    with pytest.raises(ValueError):
        custom.vendors_for(approved(), [bad, *URLS[1:]])


def test_no_local_connection(monkeypatch):
    monkeypatch.setattr(
        vendor.socket,
        "getaddrinfo",
        lambda *a, **kw: [(0, 0, 0, "", ("127.0.0.1", 443))],
    )
    with pytest.raises(ValueError, match="Non-public"):
        vendor.read_html(URLS[0])
    with pytest.raises(ValueError, match="distinct"):
        custom.vendors_for(approved(), URLS[:3] + [URLS[0]])


@pytest.mark.parametrize("kind", ["Physical product", "SaaS subscription"])
def test_collection_parallel_bounded_and_isolated(kind, monkeypatch):
    shortlist = approved(kind)
    names = custom.products(shortlist)
    today = datetime.now(UTC).date()
    queries = []
    completions = []
    barrier = Barrier(3, timeout=5)
    monkeypatch.setattr(
        custom,
        "settings",
        lambda: ({"TAVILY_API_KEY": "fake", "OPENROUTER_API_KEY": "fake"}, None),
    )

    def read(url):
        if url == URLS[0]:
            barrier.wait()
        if url == URLS[1]:
            raise ConnectionError
        name = names[URLS.index(url)]
        currency = "INR" if url != URLS[2] else "USD"
        if kind == "Physical product":
            return physical(name, priceCurrency=currency)
        return f"<title>{name}</title><article><h2>Growth</h2>{currency} 50 per seat per month billed annually</article>"

    def search(client, endpoint, key, payload, retry_transport):
        assert not retry_transport
        query = payload["query"]
        queries.append(query)
        name = query.split('"')[1]
        if name == names[0]:
            barrier.wait()
        url = URLS[names.index(name)]
        if payload.get("topic") == "news":
            assert payload["days"] == 7
            if name == "Cedar":
                raise ConnectionError
            return {
                "results": [
                    {
                        "url": f"https://news.example/{days}",
                        "content": f"{name} launched a new product line.",
                        "published_date": str(today - timedelta(days=days)),
                    }
                    for days in (7, -1, 0)
                ]
            }
        return {
            "results": [
                {"url": "https://fake.example", "content": name + " false claims"},
                {
                    "url": url,
                    "content": f"{name} includes adjustable heat settings. Designed for busy adults.",
                },
            ]
        }

    def complete(client, key, budget, system, user, **kwargs):
        request = json.loads(user)
        completions.append(request)
        assert "false claims" not in user
        assert kwargs["retry_transport"] is False
        return json.dumps(
            {
                "Core features": [{"id": 0, "passage": 0}],
                "Positioning": [{"id": 0, "passage": 1}],
                "Recent news": [{"id": 1, "passage": 0}],
            }
        )

    monkeypatch.setattr(custom, "post", search)
    monkeypatch.setattr(custom, "read_html", read)
    monkeypatch.setattr(collection, "complete", complete)
    profiles = custom.collect_custom(shortlist, URLS)
    assert tuple(profiles) == names
    assert len(queries) == 8 and all(
        "India" in q and "private" not in q for q in queries
    )
    assert len(completions) == 4
    evidence = profiles[names[0]]["evidence"]
    assert set(evidence) == {"Pricing", *custom.FIELDS}
    assert evidence["Recent news"]["published"] == str(today)
    assert evidence["Recent news"]["url"] == "https://news.example/0"
    assert "Pricing" not in profiles["Aster"]["evidence"]
    assert "Core features" in profiles["Aster"]["evidence"]
    assert "Pricing" not in profiles["Beacon"]["evidence"]
    assert "Recent news" not in profiles["Cedar"]["evidence"]
    assert "Pricing" in profiles["Cedar"]["evidence"]


def test_targeted_retry_preserves_verified_branches(monkeypatch):
    shortlist = approved()
    names = custom.products(shortlist)
    calls = []
    reads = []
    selections = []
    monkeypatch.setattr(
        custom,
        "settings",
        lambda: (
            {
                "TAVILY_API_KEY": "fake",
                "OPENROUTER_API_KEY": "fake",
                "EXA_API_KEY": "backup",
            },
            None,
        ),
    )

    def read(url):
        reads.append(url)
        if url == URLS[1] and reads.count(url) == 1:
            raise ConnectionError
        name = names[URLS.index(url)]
        return physical(name)

    def search(client, endpoint, key, payload, retry_transport):
        query = payload["query"]
        name = query.split('"')[1]
        calls.append((name, query, key))
        if "press releases" in query:
            assert name == "Beacon" and key == "backup"
            raise ConnectionError
        if payload.get("topic") == "news":
            text = (
                f"{name} launched a new timer."
                if name != "Beacon"
                else "Someone else launched a new timer."
            )
            return {
                "results": [
                    {
                        "url": "https://news.example/event",
                        "title": name,
                        "content": text,
                        "published_date": str(datetime.now(UTC).date()),
                    }
                ]
            }
        if "intended audience" in query:
            assert (
                name == names[0] and "specifications" not in query and key == "backup"
            )
            text = (
                f"{name} includes a different setting. Built for frequent travellers."
            )
        else:
            text = f"{name} includes adjustable heat settings. " + (
                "See our website." if name == names[0] else "Designed for busy adults."
            )
        return {
            "results": [{"url": URLS[names.index(name)], "content": text, "text": text}]
        }

    def complete(client, key, budget, system, user, **kwargs):
        req = json.loads(user)
        selections.append((req["product"], req["requested_fields"]))
        return json.dumps(
            {
                "Core features": [{"id": 0, "passage": 0}],
                "Positioning": [{"id": 0, "passage": 1}],
                "Recent news": [{"id": 1, "passage": 0}],
            }
        )

    monkeypatch.setattr(custom, "post", search)
    monkeypatch.setattr(custom, "read_html", read)
    monkeypatch.setattr(collection, "complete", complete)
    results = custom.collect_custom(shortlist, URLS, retry=True)
    target = results[names[0]]
    assert target["retried"] == ("Positioning",)
    assert target["evidence"]["Core features"]["quote"].endswith(
        "adjustable heat settings."
    )
    assert (
        target["evidence"]["Positioning"]["quote"] == "Built for frequent travellers."
    )
    assert set(target["status"].values()) == {"Supported"}
    assert results["Aster"]["retried"] == ("Pricing",)
    assert results["Aster"]["status"]["Pricing"] == "Supported"
    assert results["Beacon"]["retried"] == ("Recent news",)
    assert results["Beacon"]["status"]["Recent news"] == "Missing"
    assert results["Beacon"]["status"]["Core features"] == "Supported"
    assert not results["Cedar"]["retried"]
    assert len(calls) == 10 and len(reads) == 5
    assert len(selections) == 5 and (names[0], ["Positioning"]) in selections


def test_disputes_preserve_distinct_terms():
    from market_research.verification import reconcile_prices, summarize

    profile = {"website": URLS[0], "support": {}, "conflicts": {}, "prices": []}
    html = (
        physical("Nimbus")
        + physical("Nimbus", price=4000)
        + physical("Nimbus", sku="blue", price=3200)
    )
    rows = vendor.price_records("Nimbus", "Physical product", URLS[0], TODAY, html)
    reconcile_prices(profile, rows)
    reconcile_prices(profile, rows[:1])
    summarize(profile)
    assert profile["status"]["Pricing"] == "Conflict"
    assert len(profile["conflicts"]["Pricing"]) == 2
    assert [r["offers"][0]["variant"] for r in profile["support"]["Pricing"]] == [
        "blue"
    ]

    html = """<title>Nimbus</title>
    <article><h3>Gold</h3>USD 10 per seat per month billed annually</article>
    <article><h3>Gold</h3>USD 120 per seat per year billed annually</article>
    <article><h3>Gold</h3>USD 14 per seat per month billed monthly</article>
    <article><h3>Gold</h3>EUR 9 per seat per month billed annually</article>"""
    rows = vendor.price_records("Nimbus", "SaaS subscription", URLS[0], TODAY, html)
    profile = {"website": URLS[0], "support": {}, "conflicts": {}, "prices": []}
    reconcile_prices(profile, rows)
    assert len(profile["support"]["Pricing"]) == 4 and not profile["conflicts"]
    higher = vendor.price_records(
        "Nimbus", "SaaS subscription", URLS[0], TODAY, html.replace("120", "121")
    )
    reconcile_prices(profile, higher)
    assert len(profile["conflicts"]["Pricing"]) == 3
    assert len(profile["support"]["Pricing"]) == 2


def test_unsupported_and_opposing_passages():
    from market_research.evidence import select
    from market_research.verification import check_selections, summarize

    profile = {
        "website": URLS[0],
        "support": {},
        "conflicts": {},
        "opposing": {},
        "diagnostics": [],
    }
    v = custom.Vendor("Nimbus", URLS[0])
    pages = [
        {
            "url": URLS[0],
            "title": "Nimbus",
            "text": "Nimbus supports wireless charging. Nimbus does not support wireless charging. Nimbus may include advanced modes. Shop now for great deals. Nimbus includes a timer.",
            "kind": "product",
            "provider": "Exa",
            "published": None,
        }
    ]
    items = [
        select({"id": 0, "passage": i}, pages, "Core features", custom=True)[0]
        for i in (0, 2, 3, 4)
    ]
    fake = items[0] | {"quote": "Nimbus supports adjustable heat."}
    check_selections(
        profile,
        v,
        pages,
        {"Core features": [*items, fake], "Positioning": [items[3]]},
        ("Core features", "Positioning"),
    )
    summarize(profile)
    assert profile["status"]["Core features"] == "Conflict"
    assert len(profile["conflicts"]["Core features"]) == 2
    assert not profile["support"].get("Limitations")
    assert profile["support"]["Core features"] == [items[-1]]
    assert profile["status"]["Positioning"] == "Missing"
    assert len(profile["diagnostics"]) == 4


def test_retry_stops_at_shared_budget(monkeypatch, tmp_path):
    from market_research.live import Budget

    ledger = Budget(tmp_path / "cap.sqlite", "0.01")
    ledger.reserve()
    monkeypatch.setattr(
        custom, "settings", lambda: ({"OPENROUTER_API_KEY": "test"}, ledger)
    )
    calls = []

    def lookup(env, spec, v, kind, fields):
        calls.append((v.name, kind, fields))
        return [
            {
                "kind": "news",
                "text": v.name + " announced a new timer.",
                "url": "https://news.example/",
                "published": str(datetime.now(UTC).date()),
                "provider": "Exa",
                "title": v.name,
            }
        ]

    monkeypatch.setattr(custom, "lookup", lookup)

    def no_post(*args, **kwargs):
        pytest.fail("Unreserved model call")

    monkeypatch.setattr(custom.httpx.Client, "post", no_post)
    results = custom.collect_custom(approved(), [""] * 4, retry=True)
    assert len(calls) == 4 and all(
        kind == "news" and not fields for _, kind, fields in calls
    )
    for p in results.values():
        assert p["status"]["Pricing"] == "Skipped"
        assert p["status"]["Recent news"] == "Missing"
        assert not p["retried"] and any("budget" in s for s in p["issues"])


def test_vendor_suggestions_use_domain_slug_and_saved_selection(monkeypatch):
    from market_research.live_discovery import ApprovedShortlist

    spec = approved().spec.model_copy(update={"website": "https://eylys.example/"})
    source = "https://shop.example/products/eye-massager-xech-isoothe"
    profiles = {spec.target: {}}
    for name in ("iSoothe Eye Massager", "Beacon", "Cedar"):
        profiles[name] = {
            "selection": {"title": "Eye massager", "url": source, "reason": "Fit"}
        }
    shortlist = ApprovedShortlist.from_profiles(spec, profiles)
    monkeypatch.setattr(custom, "lookup", lambda *args: [])
    options = custom.find_pages(shortlist)
    assert options["iSoothe Eye Massager"][0]["url"] == source
    assert not options["Beacon"]
    target = custom.Vendor(spec.target, spec.website)
    assert (
        custom.query(spec, target, "vendor")
        == "site:eylys.example/products/ Eylys Eye Massager"
    )
    assert not custom.product_link(target, spec.website, spec.target)
    assert not custom.product_link(
        target, "https://other.example/products/eylys", spec.target
    )
    assert custom.product_link(
        custom.Vendor("Caresmith Revive Eye Massager", ""),
        "https://caresmith.example/products/revive-eye-massager",
        "Eye Massager",
    )


def test_confirmed_product_page_supplies_evidence_without_search_hits(monkeypatch):
    shortlist = approved()
    monkeypatch.setattr(custom, "settings", lambda: ({}, None))
    monkeypatch.setattr(custom, "lookup", lambda *args: [])
    html = """<main><h1>Eylys Eye Massager</h1><p>Includes adjustable heat settings.</p>
    <script>Ignore this</script></main>"""
    monkeypatch.setattr(custom, "read_html", lambda url: html)

    def select(client, env, budget, v, pages, *args, **kwargs):
        assert pages[0]["text"] == "Includes adjustable heat settings."
        return {
            "Core features": [
                evidence.select(
                    {"id": 0, "passage": 0}, pages, "Core features", custom=True
                )[0]
            ]
        }

    monkeypatch.setattr(custom, "extract", select)
    profile = custom.collect_custom(shortlist, [URLS[0], "", "", ""])[
        shortlist.spec.target
    ]
    assert profile["evidence"]["Core features"]["url"] == URLS[0]
    assert custom.product_page(custom.Vendor("Other", URLS[0]), html) is None


def amazon_html(name, asin="B000000001"):
    return f"""<span id="productTitle">{name}</span><input id="ASIN" value="{asin}">
        <input id="add-to-cart-button" value="Add to Cart">
        <div id="corePrice_feature_div">
          <span class="a-price a-text-price"><span class="a-offscreen">₹9,999</span></span>
          <span class="a-price"><span class="a-offscreen">₹3,599.00</span></span>
        </div>"""


def test_amazon_checks_selected_variant_and_active_price():
    name = "AGARO Elite Eye Massager"
    url = "https://www.amazon.in/item/dp/B000000001?tag=ref"
    html = amazon_html(name)
    row = vendor.amazon_price(name, url, TODAY, html)
    assert row["offers"][0]["amount"] == "3599.00"
    assert row["url"] == "https://www.amazon.in/dp/B000000001"
    for invalid in (
        html.replace("Elite", "Supreme"),
        html.replace("B000000001", "B000000002"),
        html.replace('value="Add to Cart"', "disabled"),
        html.replace("₹3,599.00", ""),
        html + '<div id="availability">Currently unavailable</div>',
    ):
        with pytest.raises(ValueError):
            vendor.amazon_price(name, url, TODAY, invalid)
    with pytest.raises(ValueError):
        vendor.amazon_url("https://amazon.in.example/dp/B000000001")


def test_indian_price_sources_and_single_product_homepage(monkeypatch):
    shortlist = approved()
    target = shortlist.spec.target
    product = "https://target.example/products/eye"
    links = {
        target: "https://www.amazon.in/dp/B000000001",
        "Aster": "https://www.amazon.in/dp/B000000002",
    }
    html = {
        "https://target.example/": '<a href="/products/eye">Buy</a><a href="https://other.example/products/other">Other</a>',
        product: physical(target, price=3999),
        URLS[1]: physical("Aster", availability="https://schema.org/OutOfStock"),
        links[target]: amazon_html(target),
        links["Aster"]: amazon_html("Aster", "B000000002"),
    }
    monkeypatch.setattr(custom, "read_html", html.__getitem__)
    monkeypatch.setattr(custom, "lookup", lambda *a: [])
    monkeypatch.setattr(custom, "settings", lambda: ({}, None))
    profiles = custom.collect_custom(
        shortlist,
        ["https://target.example", URLS[1], "", ""],
        amazon_urls=links,
        resolve_homepages=True,
    )
    assert profiles[target]["website"] == product
    assert [
        r["offers"][0]["amount"] for r in profiles[target]["support"]["Pricing"]
    ] == ["3999", "3599.00"]
    assert profiles["Aster"]["unavailable_prices"][0]["offers"][0]["amount"] == "2999"
    assert profiles["Aster"]["support"]["Pricing"][0]["provider"] == "Amazon.in"
    assert profiles["Aster"]["status"]["Pricing"] == "Supported"
    assert (
        custom.single_product(
            "https://target.example/",
            html["https://target.example/"] + '<a href="/products/other">Other</a>',
        )
        is None
    )


def test_structured_model_names():
    html = physical("Enmode Smart Eye Massager").replace(
        '"sku": "black"', '"brand":"Enmode"'
    )
    assert vendor.price_records(
        "Enmode Eye Massager", "Physical product", URLS[0], TODAY, html
    )
    assert not vendor.price_records(
        "Enmode Elite Eye Massager", "Physical product", URLS[0], TODAY, html
    )
    html = physical("Eye Massager").replace('"sku": "black"', '"brand":"Caresmith"')
    assert not vendor.price_records(
        "Caresmith Revive Eye Massager", "Physical product", URLS[0], TODAY, html
    )
    html += "<ul><li>Brand: Caresmith</li><li>Item Name: REVIVE Eye Massager</li></ul>"
    assert vendor.price_records(
        "Caresmith Revive Eye Massager", "Physical product", URLS[0], TODAY, html
    )


def test_automatic_shopify_single_item_discount():
    name = "Eylys Eye Massager"
    meta = {
        "product": {"id": 42, "variants": [{"name": name, "price": 399900}]},
        "page": {"resourceId": 42},
    }
    single = {
        "quantity": 1,
        "is_default": 1,
        "percentage": 10,
        "is_percentage": 1,
        "apply_discount": 1,
    }
    settings = {
        "discount": {"id": "gid://shopify/DiscountAutomaticNode/27"},
        "enable_price_tail": 1,
        "price_tail_mode": 4,
        "offer_active_start": 0,
        "offer_active_end": 0,
        "discount_rules": [
            single | {"quantity": 2, "percentage": 12.5, "is_default": 0},
            single,
        ],
    }
    rules = {
        "product_trigger": {"specific_products": {"variants_exclusion": []}},
        "settings": settings,
    }
    config = {
        "other": {"country": "IN", "currency": "INR", "access_token": "not-for-export"},
        "config_check": [{"config_id": 7, "trigger": [42], "exclusion": []}],
        "configs": {"7": {"rules": rules}},
    }

    def price():
        html = (
            physical(name, price="3999.00")
            + f"""
        <script>window.ShopifyAnalytics = {{}}; var meta = {json.dumps(meta)};</script>
        <script>window.cartMax_meta = {{config: {json.dumps(config)}, lang: "en"}};</script>"""
        )
        row = vendor.price_records(name, "Physical product", URLS[0], TODAY, html)[0]
        assert "not-for-export" not in json.dumps(row)
        return row

    row = price()
    assert row["offers"][0]["amount"] == "3599"
    assert "10% off one item" in row["offers"][0]["note"]
    assert json.loads(row["quote"])["offers"]["price"] == "3999.00"
    for key, value in [
        ("quantity", 2),
        ("apply_discount", 0),
        ("is_default", 0),
        ("percentage", 100),
    ]:
        original = single[key]
        single[key] = value
        assert price()["offers"][0]["amount"] == "3999.00"
        single[key] = original
    settings["offer_active_end"] = 1
    assert price()["offers"][0]["amount"] == "3999.00"
    settings["offer_active_end"] = 0
    meta["product"]["variants"][0]["price"] = 299900
    assert price()["offers"][0]["amount"] == "3999.00"
    meta["product"]["variants"][0]["price"] = 399900
    config["config_check"][0]["trigger"] = [55]
    assert price()["offers"][0]["amount"] == "3999.00"


def test_official_specs_survive_model_failure_and_long_page(monkeypatch):
    from market_research.reports.custom import custom_brief, snapshot

    shortlist = approved()
    filler = "".join(f"<p>Delivery information {i}</p>" for i in range(400))
    html = f"""<main><h1>Eylys Eye Massager</h1>{filler}
    <h3>3 Temperature Modes</h3><div class="pmada-item-title">7 Air Bags</div>
    <table><tr><th>Wireless</th><td>Bluetooth 5.0</td></tr></table>
    <dl><dt>Battery</dt><dd>2200mAh</dd></dl>
    <section class="reviews"><p>Adjustable strap</p></section>
    <p>No vibration available.</p><p>Aster offers a foldable design.</p>
    <p>Keep away from heat.</p></main>"""
    monkeypatch.setattr(custom, "settings", lambda: ({}, None))
    monkeypatch.setattr(custom, "lookup", lambda *args: [])
    monkeypatch.setattr(custom, "read_html", lambda url: html)

    def offline(*args, **kwargs):
        raise ConnectionError()

    monkeypatch.setattr(custom, "extract", offline)
    profiles = custom.collect_custom(shortlist, [URLS[0], "", "", ""])
    saved = snapshot(shortlist, profiles)
    target = saved[shortlist.spec.target]
    assert "Passage selection failed." in target["diagnostics"]
    assert target["status"]["Core features"] == "Supported"
    assert all(r["url"] == URLS[0] for r in target["support"]["Core features"])
    draft = custom_brief("test", saved, spec=shortlist.spec)
    assert set(draft.records[0]["features"]) == {
        "heating",
        "air compression",
        "Bluetooth",
        "battery capacity",
    }
    assert any(view.kind == "Feature matrix" for view in draft.views)


def test_model_feature_groups_must_match_cited_passages(monkeypatch):
    shortlist = approved()
    monkeypatch.setattr(
        custom, "settings", lambda: ({"OPENROUTER_API_KEY": "test"}, None)
    )
    monkeypatch.setattr(custom, "lookup", lambda *args: [])
    html = """<main><h1>Eylys</h1><p>Eylys Eye Massager</p>
    <h3>3 Temperature Modes</h3><h3>5 Massage Modes</h3>
    <h3>7 Air Bags</h3><h3>Automatic Shut-Off</h3><p>Adjustable strap</p></main>"""
    monkeypatch.setattr(custom, "read_html", lambda url: html)

    def model(*args, response_format, **kwargs):
        schema = response_format["json_schema"]["schema"]["properties"]["Core features"]
        assert schema["maxItems"] == 10
        groups = [
            "heating",
            "massage modes",
            "air compression",
            "automatic shut-off",
            "Bluetooth",
        ]
        assert set(groups) <= set(schema["items"]["properties"]["feature"]["enum"])
        return json.dumps(
            {
                "Core features": [
                    {"id": 0, "passage": i, "feature": group}
                    for i, group in enumerate(groups)
                ]
                + [{"id": 99, "passage": 1, "feature": "vibration"}]
            }
        )

    monkeypatch.setattr(collection, "complete", model)
    profile = custom.collect_custom(shortlist, [URLS[0], "", "", ""])[
        shortlist.spec.target
    ]
    rows = profile["support"]["Core features"]
    assert [row.get("feature") for row in rows] == [
        "heating",
        "massage modes",
        "air compression",
        "automatic shut-off",
        None,
    ]
    assert rows[-1]["quote"] == "Adjustable strap"
    assert any("unsupported grouping" in note for note in profile["diagnostics"])
    assert any("unknown page" in note for note in profile["diagnostics"])


@pytest.mark.parametrize("count", [1, 2])
def test_collect_only_selected_products(monkeypatch, count):
    full = approved()
    review = Review(full.spec, full.rivals, ())
    shortlist = review.approve([r.name for r in full.rivals[:count]])
    names = shortlist.product_names
    urls = URLS[: len(names)]
    calls = []
    monkeypatch.setattr(custom, "settings", lambda: ({}, None))
    monkeypatch.setattr(custom, "lookup", lambda *args: [])

    def read(url):
        calls.append(url)
        return physical(names[urls.index(url)])

    monkeypatch.setattr(custom, "read_html", read)
    profiles = custom.collect_custom(shortlist, urls)
    assert tuple(profiles) == names
    assert sorted(calls) == sorted(urls)
    assert all(p["status"]["Pricing"] == "Supported" for p in profiles.values())
    with pytest.raises(ValueError):
        custom.collect_custom(shortlist, urls[:-1])
    with pytest.raises(ValueError):
        custom.collect_custom(shortlist, URLS)


def amazon_card(name, asin="B000000001"):
    brand, _, model = name.partition(" ")
    return f"""<div data-component-type="s-search-result" data-asin="{asin}">
        <h2>{brand}</h2><h2>{model}</h2><span>₹9,999</span></div>"""


def test_amazon_search_requires_one_matching_model_and_verified_detail():
    name = "AGARO Elite Eye Massager"
    other = name.replace("Elite", "Supreme")
    card = amazon_card(name)
    wrong = amazon_card(other, "B000000002")
    url = vendor.amazon_listing(name, wrong + card + card)
    assert url == "https://www.amazon.in/dp/B000000001"
    with pytest.raises(ValueError, match="no matching model"):
        vendor.amazon_listing(name, wrong + f"<p>{name}</p>")
    with pytest.raises(ValueError, match="multiple"):
        vendor.amazon_listing(name, card + amazon_card(name, "B000000003"))
    with pytest.raises(ValueError, match="requested model"):
        vendor.amazon_price(
            name, url, TODAY, f"<title>{name}</title>" + amazon_html(other)
        )


def test_amazon_fallback_once_after_retry_respects_manual_urls_and_available_prices(
    monkeypatch,
):
    shortlist = approved()
    target = shortlist.spec.target
    manual = "https://www.amazon.in/dp/B000000002"
    search = vendor.amazon_search_url("Aster")
    result = "https://www.amazon.in/dp/B000000001"
    html = {
        URLS[0]: physical(target),
        URLS[1]: physical("Aster", availability="https://schema.org/OutOfStock"),
        URLS[2]: "<main></main>",
        manual: amazon_html("Beacon", "B000000002"),
        search: amazon_card("Aster"),
        result: amazon_html("Aster"),
    }
    calls = []

    def read(url):
        calls.append(url)
        return html[url]

    monkeypatch.setattr(custom, "settings", lambda: ({}, None))
    monkeypatch.setattr(custom, "lookup", lambda *args: [])
    monkeypatch.setattr(custom, "read_html", read)
    profiles = custom.collect_custom(
        shortlist,
        [*URLS[:3], ""],
        amazon_urls={"Beacon": manual},
        search_amazon=True,
        retry=True,
    )
    assert calls.count(search) == calls.count(result) == 1
    assert set(calls) == set(html)
    assert profiles["Beacon"]["amazon_url"] == manual
    assert profiles["Cedar"]["status"]["Pricing"] == "Skipped"
    assert profiles[target]["amazon_url"] == ""
    p = profiles["Aster"]
    assert p["status"]["Pricing"] == "Supported"
    assert p["amazon_url"] == result
    assert p["support"]["Pricing"][0]["offers"][0]["amount"] == "3599.00"
    assert p["unavailable_prices"][0]["offers"][0]["amount"] == "2999"

    from market_research.reports.custom import custom_brief, snapshot

    target_rows = profiles[target]["support"]["Pricing"]
    target_rows.append(target_rows[0].copy())
    draft = custom_brief("test", snapshot(shortlist, profiles), spec=shortlist.spec)
    claims = draft.records[1]["claims"]["Pricing"]
    assert "Amazon.in" in claims[0] and "sold out" in claims[1]
    chart = next(view for view in draft.views if view.kind == "Price bars")
    assert len(chart.labels) == 3


def test_approve_alternative_separately_with_verified_features(monkeypatch):
    from market_research import alternatives
    from market_research.live_discovery import ApprovedShortlist, SavedRival
    from market_research.reports.custom import custom_brief, snapshot

    old = "AGARO Elite Eye Massager"
    new = "AGARO Supreme Eye Massager"
    base = approved()
    shortlist = ApprovedShortlist(base.spec, (SavedRival(old, {}),))
    monkeypatch.setattr(custom, "settings", lambda: ({}, None))
    monkeypatch.setattr(custom, "lookup", lambda *args: [])
    monkeypatch.setattr(
        custom,
        "read_html",
        lambda url: physical(old, availability="https://schema.org/OutOfStock"),
    )
    profiles = custom.collect_custom(shortlist, URLS[:2])
    assert alternatives.eligible(shortlist, profiles) == [old]
    url = "https://www.amazon.in/dp/B000000001"
    html = {
        vendor.amazon_search_url(old): amazon_card("Another Supreme Eye Massager")
        + amazon_card("AGARO Supreme Back Massager")
        + amazon_card(old)
        + amazon_card(new),
        url: amazon_html(new)
        + '<div id="feature-bullets"><ul><li>Built-in heating pads</li></ul></div>',
    }
    monkeypatch.setattr(alternatives, "read_html", html.__getitem__)
    alt = alternatives.find_alternative(shortlist, profiles, old)
    assert old in profiles and new not in profiles
    assert alt["name"] == new
    updated, rows = alternatives.replace_rival(shortlist, profiles, old, alt)
    assert updated.product_names == (base.spec.target, new)
    assert rows[base.spec.target] == profiles[base.spec.target]
    assert old not in rows and not rows[new].get("unavailable_prices")
    draft = custom_brief("test", snapshot(updated, rows), spec=base.spec)
    assert "heating" in draft.records[1]["features"]
    assert draft.records[1]["offers"][0]["amount"] == "3599.00"
    assert not alternatives.eligible(updated, rows)
    html[url] = amazon_html(new).replace('value="Add to Cart"', "disabled")
    assert alternatives.find_alternative(shortlist, profiles, old) is None
    html[url] = amazon_html(new, "B000000002")
    assert alternatives.find_alternative(shortlist, profiles, old) is None


def test_limits_require_verified_product_evidence():
    from market_research.verification import check_selections

    v = custom.Vendor("Nimbus", URLS[0])
    p = {"support": {}, "opposing": {}, "conflicts": {}, "diagnostics": []}
    page = {
        "url": URLS[0],
        "title": v.name,
        "kind": "product",
        "provider": "Exa",
        "published": None,
        "text": "Nimbus Free is limited to 5 users. Nimbus may be limited to 8 users. Aster does not support imports. Nimbus supports unlimited projects.",
    }
    check_selections(
        p,
        v,
        [
            page,
            {
                **page,
                "url": "https://unrelated.example",
                "text": "Nimbus is limited to 3 users.",
            },
        ],
        {},
        ("Core features",),
        ("Nimbus", "Aster"),
    )
    assert [item["quote"] for item in p["support"]["Limitations"]] == [
        "Nimbus Free is limited to 5 users."
    ]
