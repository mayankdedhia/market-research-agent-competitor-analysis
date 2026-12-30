import json

import pytest
from pydantic import HttpUrl
from streamlit.testing.v1 import AppTest

from market_research import live_discovery as live
from market_research.intake import PlanDraft
from market_research.providers import Page

NAMES = ["Aster", "Beacon", "Cedar", "Delta"]
PLAN = PlanDraft.propose(
    "Eylys Eye Massager in India",
    brand="Eylys",
    kind="Physical product",
    market="eye massagers",
    buyer="adults",
    exclusions="No Brand",
    instructions="hidden",
)


def row(name, **changes):
    return {
        "name": name,
        "source": 1,
        "quote": f"{name} available in India",
        "reason": "Comparable use",
        "product": 4,
        "buyer": 3,
        "region": 2,
    } | changes


def fixture(rows, provider="Exa"):
    page = Page(
        HttpUrl(f"https://{provider}.example"),
        "",
        ", ".join(f"{r['name']} available in India" for r in rows),
    )
    return list(live.assessments(json.dumps({"candidates": rows}), provider, [page]))


def test_filters_quotes_aliases_and_regions():
    evidence = fixture(
        [
            row("Eylys Pro"),
            row("No-Brand Max"),
            row("Missing", quote="fabricated"),
            row("Abroad", region=0),
            row("Ghost", source=2),
        ]
    )
    evidence += fixture(
        [
            row("Aster"),
            row("Aster Plus", aliases=["Aster"]),
            row("Rebrand", aliases=["No Brand"]),
            row("AsterPlus"),
        ],
        "Context",
    )
    review = live.rank_matches(PLAN.spec, evidence)
    assert len(review.ranked) == 1
    assert len(review.ranked[0].evidence) == 3
    with pytest.raises(ValueError):
        review.approve(["Aster"] * 3)


def test_saas_clarification_and_revision(monkeypatch):
    plan = PlanDraft.propose("Nimbus in India", buyer="designers")
    monkeypatch.setattr(
        live, "settings", lambda: ({"OPENROUTER_API_KEY": "test"}, None)
    )
    monkeypatch.setattr(
        live, "complete", lambda *a, **kw: '{"question":"Which Nimbus?"}'
    )
    assert live.suggest(plan, plan.confirmation) == (plan, "Which Nimbus?")
    assert live.clarification(plan.spec)
    monkeypatch.setattr(
        live,
        "complete",
        lambda *a, **kw: (
            '{"brand":"Nimbus","kind":"SaaS subscription","market":"workflow","buyer":"other"}'
        ),
    )
    new, _ = live.suggest(plan, plan.confirmation)
    assert not live.clarification(new.spec)
    assert new.spec.buyer == "designers"
    assert new.spec.geography == "India"
    assert new.origin("market") == "Suggested"
    assert live.clarification(new.edit(target="Other").spec)
    with pytest.raises(ValueError, match="latest"):
        live.discover_live(new, plan.confirmation)
    review = live.rank_matches(new.spec, fixture([row(n) for n in NAMES]))
    assert review.approve(NAMES[1:]).spec == new.spec


def test_partial_failure_and_disclosure(monkeypatch):
    calls = []
    env = dict.fromkeys([*live.KEYS.values(), "OPENROUTER_API_KEY"], "test")
    monkeypatch.setattr(live, "settings", lambda: (env, None))

    def post(client, url, key, payload, retry_transport):
        assert not retry_transport
        calls.append(payload["query"])
        if "context" in url:
            raise ConnectionError
        return {
            "results": [
                {
                    "title": ", ".join(f"{n} available in India" for n in NAMES),
                    "url": url,
                }
            ]
        }

    def complete(client, key, budget, prompt, user, retry_transport):
        assert not retry_transport
        assert "hidden" not in user
        assert json.loads(user)["scope"] == live.public_scope(PLAN.spec)
        return json.dumps({"candidates": [row(n) for n in NAMES]})

    monkeypatch.setattr(live, "post", post)
    monkeypatch.setattr(live, "complete", complete)
    review = live.discover_live(PLAN, PLAN.confirmation)
    assert calls == [live.query_for(PLAN.spec)] * 3
    assert "hidden" not in calls[0]
    assert "Context" in review.warnings[0]
    assert len(review.ranked) == 4
    assert review.ranked[0].score == 10
    assert {e.provider for e in review.ranked[0].evidence} == {"Tavily", "Exa"}
    with pytest.raises(ValueError):
        review.approve(["Aster", "Beacon", "unknown"])
    monkeypatch.setattr(live, "post", lambda *a, **kw: {"results": []})
    assert not live.discover_live(PLAN, PLAN.confirmation).ranked


def test_custom_approval(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_DIR", str(tmp_path))
    calls = []

    def discover(plan, token):
        calls.append(token)
        return live.rank_matches(plan.confirm(token), fixture([row(n) for n in NAMES]))

    monkeypatch.setattr("market_research.discovery_ui.discover_live", discover)
    app = AppTest.from_file("../app.py", default_timeout=15).run()

    def click(label):
        next(b for b in app.button if b.label == label).click().run()
        assert not app.exception

    app.text_input(key="request").set_value(PLAN.query).run()
    click("Propose new plan")
    app.radio(key="mode").set_value("Use a form · Edit fields").run()
    for k in ("brand", "buyer", "market"):
        app.text_input(key="field_" + k).set_value(getattr(PLAN.spec, k)).run()
    app.selectbox(key="field_kind").set_value(PLAN.spec.kind).run()
    assert not calls
    click("Confirm scope and discover")
    assert next(b for b in app.button if b.label == "Approve shortlist").disabled
    app.multiselect[0].set_value(NAMES[1:]).run()
    click("Approve shortlist")
    assert [m.name for m in app.session_state.approved_shortlist.rivals] == NAMES[1:]
    collections = []

    retry_choices = []

    def collect(approved, urls, *, retry, search_amazon):
        assert search_amazon
        retry_choices.append(retry)
        collections.append((approved.spec.target, tuple(urls)))
        return {
            approved.spec.target: {
                "status": {
                    "Core features": "Supported",
                    "Pricing": "Missing",
                    "Positioning": "Missing",
                    "Recent news": "Missing",
                },
                "conflicts": {},
                "observed": "2026-12-30",
                "issues": [],
                "support": {
                    "Core features": [
                        {
                            "quote": "Adjustable heat settings.",
                            "url": urls[0],
                            "provider": "Tavily",
                            "published": None,
                        }
                    ]
                },
            }
        }

    monkeypatch.setattr("market_research.collection_ui.collect_custom", collect)
    monkeypatch.setattr(
        "market_research.collection_ui.find_pages",
        lambda a: {
            a.spec.target: [{"title": "Vendor", "url": "https://target.example/buy"}]
        },
    )
    click("Find vendor pages")
    click("Use this page")
    assert not collections
    click("Confirm pages and collect")
    app.run()
    assert collections == [
        (PLAN.spec.target, ("https://target.example/buy", "", "", ""))
    ]
    assert any(t.value == "Adjustable heat settings." for t in app.text)
    next(t for t in app.text_input if t.label == "Official URL 1").set_value(
        "https://target.example/new"
    ).run()
    assert "custom_profiles" not in app.session_state
    next(c for c in app.checkbox if "Allow one retry" in c.label).check().run()
    assert any("$0.08" in c.value for c in app.caption)
    click("Confirm pages and collect")
    assert retry_choices == [False, True]
    app.multiselect[0].set_value(NAMES[:3]).run()
    assert "custom_profiles" not in app.session_state
    assert "approved_shortlist" not in app.session_state
    click("Approve shortlist")
    app.text_input(key="field_buyer").set_value("other").run()
    assert "approved_shortlist" not in app.session_state
    assert "discovery_review" not in app.session_state
    assert len(calls) == 1


def test_model_budget_stops_before_second_completion(tmp_path, monkeypatch):
    env = dict.fromkeys([*live.KEYS.values(), "OPENROUTER_API_KEY"], "test")
    budget = live.Budget(tmp_path / "ledger.sqlite", "0.01")
    monkeypatch.setattr(live, "settings", lambda: (env, budget))
    calls = []

    class Client:
        def __init__(self, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def post(self, url, headers, json):
            calls.append(url)
            if "openrouter" in url:
                body = {"choices": [{"message": {"content": '{"candidates":[]}'}}]}
            else:
                body = {"results": [{"title": "Alternatives", "url": url}]}
            return live.httpx.Response(200, json=body)

    monkeypatch.setattr(live.httpx, "Client", Client)
    review = live.discover_live(PLAN, PLAN.confirmation)
    assert sum("openrouter" in url for url in calls) == 1
    assert "budget" in review.warnings[-1]
    assert not review.ranked


def test_approval_available_for_any_nonempty_shortlist(monkeypatch):
    for count in range(4):
        review = live.rank_matches(PLAN.spec, fixture([row(n) for n in NAMES[:count]]))
        monkeypatch.setattr(
            "market_research.discovery_ui.discover_live",
            lambda *args, result=review: result,
        )

        def render():
            import streamlit as st

            from market_research.discovery_ui import show_discovery

            show_discovery(st.session_state.plan, False)

        app = AppTest.from_function(render)
        app.session_state.plan = PLAN
        app.run()
        next(
            b for b in app.button if b.label == "Confirm scope and discover"
        ).click().run()
        assert not app.exception
        approve = next(b for b in app.button if b.label == "Approve shortlist")
        assert approve.disabled == (count == 0)
        assert "approved_shortlist" not in app.session_state
        if not count:
            assert any("No competitors qualified" in w.value for w in app.warning)
            continue
        approve.click().run()
        assert not app.exception
        assert len(app.session_state.approved_shortlist.rivals) == count
        assert (
            sum(t.label.startswith("Official URL") for t in app.text_input) == count + 1
        )
        assert any(f"${(count + 1) / 100:.2f}" in c.value for c in app.caption)


def test_eylys_suggestion_unlocks_category_search(monkeypatch):
    plan = PlanDraft.propose("Eylys Eye Massager in India")
    buyer = "Individuals seeking eye relaxation and relief"
    monkeypatch.setattr(
        live, "settings", lambda: ({"OPENROUTER_API_KEY": "test"}, None)
    )

    def suggest_details(client, key, budget, prompt, user, **kwargs):
        assert "competitor search" in prompt
        assert json.loads(user) == {
            "target": "Eylys Eye Massager",
            "geography": "India",
        }
        return json.dumps(
            {
                "brand": "Eylys",
                "kind": "Physical product",
                "market": "eye massagers",
                "buyer": buyer,
                "question": "",
            }
        )

    monkeypatch.setattr(live, "complete", suggest_details)
    updated, question = live.suggest(plan, plan.confirmation)
    assert not question and not live.clarification(updated.spec)
    assert (
        live.query_for(updated.spec)
        == "Eylys Eye Massager alternatives eye massagers in India buy price INR"
    )
    assert live.public_scope(updated.spec)["buyer"] == buyer


def test_product_names_must_appear_verbatim_in_quote():
    quote = "Aster Supreme — Best Overall"
    page = Page(HttpUrl("https://shop.example"), "Eye massagers in India", quote)
    rows = [
        row("Aster Supreme Eye Massager", quote=quote),
        row("Aster Supreme", quote=quote),
    ]
    evidence = live.assessments(json.dumps({"candidates": rows}), "Exa", [page])
    assert [e.assessment.name for e in evidence] == ["Aster Supreme"]


def test_manual_urls_survive_hidden_form_and_retry(monkeypatch):
    def render():
        import streamlit as st

        from market_research.collection_ui import show_collection

        if st.toggle("Update product URLs", value=True):
            show_collection(
                st.session_state.shortlist, "draft", saved=st.session_state.saved
            )

    shortlist = live.rank_matches(PLAN.spec, fixture([row(n) for n in NAMES])).approve(
        NAMES[:3]
    )
    names = [PLAN.spec.target, *NAMES[:3]]
    urls = [
        f"https://{n}.example/products/eye"
        for n in ["target", "aster", "beacon", "cedar"]
    ]
    calls = []

    link = "https://www.amazon.in/dp/B000000001"

    def collect(approved, submitted, *, retry, amazon_urls, search_amazon):
        assert search_amazon
        calls.append((list(submitted), retry, amazon_urls))
        raise ConnectionError

    monkeypatch.setattr("market_research.collection_ui.collect_custom", collect)
    app = AppTest.from_function(render)
    app.session_state.shortlist = shortlist
    app.session_state.saved = {name: {"website": ""} for name in names}
    app.run()
    for widget, url in zip(app.text_input[:4], urls, strict=True):
        widget.set_value(url)
    app.text_input[4].set_value(link)
    app.run()
    app.toggle[0].set_value(False).run()
    app.toggle[0].set_value(True).run()
    assert [w.value for w in app.text_input[:4]] == urls
    app.checkbox[0].check().run()
    app.button[-1].click().run()
    assert calls == [(urls, True, {names[0]: link})]
    assert app.text_input[4].value == link
    assert [w.value for w in app.text_input[:4]] == urls
    app.text_input[2].set_value("").run()
    app.toggle[0].set_value(False).run()
    app.toggle[0].set_value(True).run()
    assert app.text_input[2].value == ""


def test_rediscovery_restores_urls_by_product_only_in_same_plan():
    def render():
        import streamlit as st

        from market_research.collection_ui import show_collection

        state = st.session_state
        show_collection(state.shortlist, state.token, session_id=state.plan_id)

    review = live.rank_matches(PLAN.spec, fixture([row(n) for n in NAMES]))
    app = AppTest.from_function(render)
    app.session_state.shortlist = review.approve(NAMES[:3])
    app.session_state.plan_id = "first"
    app.session_state.token = "attempt1"
    app.run()
    for widget, name in zip(app.text_input[1:4], NAMES[:3], strict=True):
        widget.set_value(f"https://{name}.example/buy")
    app.run()
    app.session_state.shortlist = review.approve(["Cedar", "Delta", "Aster"])
    app.session_state.token = "attempt2"
    app.run()
    assert [w.value for w in app.text_input[:4]] == [
        "",
        "https://Cedar.example/buy",
        "",
        "https://Aster.example/buy",
    ]
    app.session_state.plan_id = "second"
    app.session_state.token = "attempt3"
    app.run()
    assert [w.value for w in app.text_input[:4]] == [""] * 4


def test_tavily_cites_original_passages_after_target_filter(monkeypatch):
    plan = PLAN.edit(website="https://eylys.example/")
    env = {"TAVILY_API_KEY": "test", "OPENROUTER_API_KEY": "test"}
    monkeypatch.setattr(live, "settings", lambda: (env, None))
    quote = "Aster | adjustable heat — ₹3,999"
    results = [
        {"url": f"https://shop.eylys.example/{i}", "title": "Eylys"} for i in range(6)
    ] + [
        {
            "url": "https://reviews.example/list",
            "title": "Best eye massagers",
            "content": quote,
        }
    ]
    monkeypatch.setattr(live, "post", lambda *args, **kwargs: {"results": results})
    candidate = row("Aster", passage=2)
    del candidate["quote"]
    candidates = [candidate]

    def complete(client, key, budget, prompt, user, **kwargs):
        assert json.loads(user)["pages"] == [
            [1, [[1, "Best eye massagers"], [2, quote]]]
        ]
        return json.dumps({"candidates": candidates})

    monkeypatch.setattr(live, "complete", complete)
    assert plan.spec.website not in live.query_for(plan.spec)
    review = live.discover_live(plan, plan.confirmation)
    assert review.ranked[0].evidence[0].assessment.quote == quote
    assert not any("Tavily" in w for w in review.warnings)
    candidates[:] = [
        candidate | change
        for change in (
            {"passage": 1},
            {"source": 2},
            {"passage": 99},
            {"name": "Ghost"},
            {"quote": "forged"},
        )
    ]
    rejected = live.discover_live(plan, plan.confirmation)
    assert not rejected.ranked
    assert "citation checks" in rejected.warnings[0]
    candidates.clear()
    assert (
        "proposed no alternatives"
        in live.discover_live(plan, plan.confirmation).warnings[0]
    )


@pytest.mark.parametrize(
    "detail,region,expected",
    [
        ("with Bluetooth and soothing heat", 2, False),
        ("sold by Homedics USA for USD 39", 2, False),
        ("featured in India’s top 10", 2, False),
        ("not available in India at ₹3,999", 2, False),
        ("out of stock | INR 3,999", 2, False),
        ("available in India", 1, False),
        ("available in India", 2, True),
        ("| ₹3,999 | Check price", 2, True),
        ("| Rs. 3,999", 2, True),
        ("$39. Other product available in India", 2, False),
    ],
)
def test_india_shortlist_requires_local_product_evidence(detail, region, expected):
    name = "HoMedics NuView Cordless Eye Massager"
    quote = f"{name} {detail}"
    page = Page(
        HttpUrl("https://guide.example/list"), "Best eye massagers in India", quote
    )
    raw = json.dumps({"candidates": [row(name, quote=quote, region=region)]})
    evidence = list(live.assessments(raw, "Tavily", [page]))
    assert len(evidence) == 1
    assert bool(live.rank_matches(PLAN.spec, evidence).ranked) is expected
    assert live.rank_matches(PLAN.edit(geography="worldwide").spec, evidence).ranked


def test_existing_india_session_rechecks_old_shortlist_without_provider_calls():
    def render():
        import streamlit as st

        from market_research.discovery_ui import show_discovery

        show_discovery(st.session_state.plan, False)

    stale = live.Review(
        PLAN.spec,
        tuple(live.Match((e,)) for e in fixture([row(n, region=1) for n in NAMES])),
        (),
    )
    app = AppTest.from_function(render)
    app.session_state.plan = PLAN
    app.session_state.discovery_token = PLAN.confirmation
    app.session_state.discovery_review = stale
    app.session_state.approved_shortlist = stale.approve(NAMES[:3])
    app.run()
    assert not app.exception
    assert not app.session_state.discovery_review.ranked
    assert "approved_shortlist" not in app.session_state
    assert any("India availability" in warning.value for warning in app.warning)


def test_eylys_named_rivals_are_checked_separately_without_model(monkeypatch):
    names = [
        "AGARO Elite Eye Massager",
        "Enmode Eye Massager",
        "Caresmith Revive Eye Massager",
    ]
    plan = PLAN.edit(market="Eye Massager product category", rivals=",".join(names))
    monkeypatch.setattr(live, "environment", lambda: {"TAVILY_API_KEY": "test"})
    monkeypatch.setattr(
        live, "complete", lambda *a, **kw: pytest.fail("unexpected model call")
    )
    calls = []

    def search(client, url, key, payload, retry_transport):
        assert not retry_transport
        calls.append(payload["query"])
        model = payload["query"].split(" Eye Massager")[0]
        return {
            "results": [
                {
                    "url": "https://guide.example/list",
                    "title": "Best Eye Massagers in India",
                    "content": f"| 9/10 | {model} | Heat | ₹3,999 |",
                },
                {
                    "url": "https://store.example/product",
                    "title": model + " Eye Massager",
                    "content": "Out of stock",
                },
            ]
        }

    monkeypatch.setattr(live, "post", search)
    review = live.discover_live(plan, plan.confirmation)
    assert calls == [f"{n} India buy price INR" for n in names]
    assert [m.name for m in review.approve(names).rivals] == names
    assert sum("Out of stock" in w for w in review.warnings) == 3
    assert "Broader discovery unavailable" in review.warnings[-1]
    assert (
        review.ranked[1].evidence[0].assessment.quote
        == "| 9/10 | Enmode | Heat | ₹3,999 |"
    )


def test_named_rivals_do_not_borrow_price_or_match_other_models(monkeypatch):
    plan = PLAN.edit(
        rivals="Aster Eye Massager,Beacon Eye Massager,Cedar Eye Massager",
        exclusions="Cedar",
    )
    monkeypatch.setattr(live, "environment", lambda: {"TAVILY_API_KEY": "test"})

    def search(client, url, key, payload, retry_transport):
        assert "Cedar" not in payload["query"]
        return {
            "results": [
                {
                    "url": "https://guide.example",
                    "title": "Eye Massagers in India",
                    "content": "| Aster Pro | ₹3999 |\n| Beacon | Out of stock | ₹100 |\n| Aster | no price |",
                },
                {
                    "url": "https://other.example",
                    "title": "Foot massagers",
                    "content": "| Aster | ₹100 |",
                },
                {
                    "url": "https://foreign.example",
                    "title": "Beacon Eye Massager",
                    "content": "Beacon Eye Massager USD 39",
                },
            ]
        }

    monkeypatch.setattr(live, "post", search)
    review = live.discover_live(plan, plan.confirmation)
    assert not review.ranked
    assert len(review.warnings) == 4
    assert "Broader discovery unavailable" in review.warnings[-1]


@pytest.mark.parametrize(
    "url,stock,qualifies",
    [
        ("https://www.amazon.in/AGARO/dp/B0GTQFKYF5", "In stock.", True),
        ("https://www.amazon.in/dp/B0GTQFKYF5", "Add to Cart", True),
        ("https://amazon.in/gp/product/B0GTQFKYF5", "Only 2 left in stock.", True),
        ("https://www.amazon.in/s?k=massager", "In stock.", False),
        ("https://www.amazon.com/dp/B0GTQFKYF5", "In stock.", False),
        ("https://amazon.in.example/dp/B0GTQFKYF5", "In stock.", False),
        ("https://www.amazon.in/dp/B0GTQFKYF5", "Currently unavailable", False),
        ("https://www.amazon.in/dp/B0GTQFKYF5", "", False),
    ],
)
def test_india_stock_is_seller_specific(monkeypatch, url, stock, qualifies):
    name = "AGARO Elite Eye Massager"
    plan = PLAN.edit(rivals=f"{name}, Beacon, Cedar")
    monkeypatch.setattr(live, "environment", lambda: {"TAVILY_API_KEY": "test"})
    pages = [
        {
            "url": "https://store.example/product",
            "title": name,
            "content": "Out of stock",
        },
        {"url": url, "title": name + " with Heat", "content": stock},
    ]
    monkeypatch.setattr(live, "post", lambda *a, **kw: {"results": pages})
    review = live.discover_live(plan, plan.confirmation)
    assert [m.name for m in review.ranked] == ([name] if qualifies else [])
    assert "store.example" in review.warnings[0]
    if qualifies:
        assert review.ranked[0].selection["url"] == url
        assert stock in review.ranked[0].selection["reason"]


@pytest.mark.parametrize(
    "excerpt,expected",
    [
        ("Add to Cart", True),
        ("[Button] Add to cart", True),
        ('<input id="add-to-cart-button" value="Add to Cart">', True),
        ('<button id="add-to-cart-button" disabled>Add to Cart</button>', False),
        (
            '<button id="add-to-cart-button" aria-disabled="true">Add to Cart</button>',
            False,
        ),
        ("Currently unavailable\nAdd to Cart", False),
        ("Add to Cart\nDisabled", False),
        ("Click Add to Cart to see prices", False),
        ("Frequently bought together\nAdd to Cart", False),
    ],
)
def test_amazon_purchase_signal_without_quantity(excerpt, expected):
    name = "AGARO Elite Eye Massager"
    page = Page(HttpUrl("https://www.amazon.in/dp/B0GTQFKYF5"), name, excerpt)
    assert bool(live.amazon_india_stock(page, name)) is expected
    assert not live.amazon_india_stock(page, "AGARO Supreme Eye Massager")
    candidate = row(name, quote=name)
    evidence = list(
        live.assessments(json.dumps({"candidates": [candidate]}), "Tavily", [page])
    )
    assert bool(live.rank_matches(PLAN.spec, evidence).ranked) is expected


@pytest.mark.parametrize("count", [1, 2, 3, 4])
def test_named_products_supplement_market_search(monkeypatch, count):
    names = [n + " Eye Massager" for n in NAMES[:count]]
    plan = PLAN.edit(rivals=", ".join(names))
    env = {"TAVILY_API_KEY": "test", "OPENROUTER_API_KEY": "test"}
    monkeypatch.setattr(live, "environment", lambda: env)
    monkeypatch.setattr(live, "settings", lambda: (env, None))
    calls = []

    def search(client, url, key, payload, retry_transport):
        query = payload["query"]
        calls.append(query)
        if query == live.query_for(plan.spec):
            assert not any(n in query for n in names)
            return {
                "results": [
                    {
                        "url": "https://guide.example/list",
                        "title": "Best eye massagers in India",
                        "content": "Aster available in India\nIris available in India\nLotus available in India\nHoMedics available in USA",
                    }
                ]
            }
        return {
            "results": [
                {
                    "url": "https://vendor.example/offer",
                    "title": query.split(" India")[0] + " available in India",
                }
            ]
        }

    def complete(client, key, budget, prompt, user, **kwargs):
        assert "rivals" not in json.loads(user)["scope"]
        return json.dumps(
            {
                "candidates": [
                    row("Aster"),
                    row("Iris"),
                    row("Lotus"),
                    row("HoMedics", quote="HoMedics available in USA"),
                ]
            }
        )

    monkeypatch.setattr(live, "post", search)
    monkeypatch.setattr(live, "complete", complete)
    review = live.discover_live(plan, plan.confirmation)
    assert len(calls) == count + 1
    assert [m.name for m in review.ranked] == [*names, "Iris", "Lotus"]
    assert review.approve([names[0], "Iris", "Lotus"]).spec == plan.spec
    if count != 3:
        return

    def render():
        import streamlit as st

        from market_research.discovery_ui import show_discovery

        show_discovery(st.session_state.plan, False)

    app = AppTest.from_function(render)
    app.session_state.plan = plan
    app.run()
    assert len(calls) == 4
    assert len(app.code) == 2
    next(b for b in app.button if b.label == "Confirm scope and discover").click().run()
    assert not app.exception
    assert app.multiselect[0].value == names
    assert app.multiselect[0].options == [*names, "Iris", "Lotus"]
    app.multiselect[0].set_value([names[0], "Iris", "Lotus"]).run()
    next(b for b in app.button if b.label == "Approve shortlist").click().run()
    assert not app.exception
    assert [m.name for m in app.session_state.approved_shortlist.rivals] == [
        names[0],
        "Iris",
        "Lotus",
    ]
    assert len(calls) == 8


def test_category_only_names_are_not_competitors():
    evidence = fixture(
        [row("Eye Massager"), row("Eye Massagers"), row("Aster Eye Massager")]
    )
    assert [m.name for m in live.rank_matches(PLAN.spec, evidence).ranked] == [
        "Aster Eye Massager"
    ]


def test_shortlist_rejects_empty_and_oversize_selection():
    review = live.rank_matches(PLAN.spec, fixture([row(n) for n in NAMES]))
    for choices in [[], NAMES, NAMES[:1] * 2]:
        with pytest.raises(ValueError):
            review.approve(choices)


def test_alternative_requires_separate_approval(monkeypatch):
    def render():
        import streamlit as st

        from market_research.collection_ui import show_alternatives

        result = show_alternatives(
            st.session_state.shortlist, st.session_state.profiles, "test"
        )
        if result:
            st.session_state.replacement = result

    old = "AGARO Elite Eye Massager"
    new = "AGARO Supreme Eye Massager"
    shortlist = live.ApprovedShortlist(PLAN.spec, (live.SavedRival(old, {}),))
    app = AppTest.from_function(render)
    app.session_state.shortlist = shortlist
    app.session_state.profiles = {
        PLAN.spec.target: {},
        old: {"status": {"Pricing": "Missing"}},
    }
    calls = []

    def find(approved, profiles, name):
        calls.append(name)
        return {
            "name": new,
            "selection": {"title": new},
            "support": {
                "Pricing": [
                    {
                        "quote": "INR 4559",
                        "url": "https://www.amazon.in/dp/B0D5HQ86ZL",
                        "provider": "Amazon.in",
                    }
                ]
            },
        }

    monkeypatch.setattr("market_research.collection_ui.find_alternative", find)
    app.run()
    assert not calls
    app.button[0].click().run()
    assert not app.exception and calls == [old]
    assert "replacement" not in app.session_state
    assert app.button[-1].label == "Approve replacement and create draft"
    app.button[-1].click().run()
    assert not app.exception and calls == [old]
    assert app.session_state.replacement[0].product_names == (PLAN.spec.target, new)
    assert app.session_state.shortlist.product_names == (PLAN.spec.target, old)
