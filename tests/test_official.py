"""Synthetic vendor cards. Offline tests must never open vendor sites."""

import httpx
import pytest

from market_research import collection, official
from market_research.reports import findings
from market_research.reports.exports import html_report

JIRA = """<script type="application/ld+json">
{"@graph":[{"name":"Jira","offers":[{"name":"Standard","priceSpecification":{"priceCurrency":"USD"}}]}]}
</script><input id="unit-count" value="10"><input name="billing" checked id="MONTHLY">
<div><div><h2><span id="pricing-plan-title-Standard">Standard</span></h2></div>
$8.60 per user / month</div>"""
CLICK = """<article><header><h3>Core</h3><div>$ 8</div><del>Regular price $ 14</del>
<div>user / mo · billed yearly</div></header></article>"""
TRELLO = """<div><div><h2>Standard</h2></div>$ 4 USD Per user/month if billed annually ($6 billed monthly)</div>"""


def test_calculator_currency_and_quantity():
    item = official.parse("atlassian.com", JIRA)[0]["offers"][0]
    assert item["amount"] == "8.60" and "10 users" in item["note"]
    for bad in [
        JIRA.replace("USD", "CAD"),
        JIRA.replace("$", "￥"),
        JIRA.replace("checked", ""),
    ]:
        assert not official.parse("atlassian.com", bad)
    annual = JIRA.replace("MONTHLY", "ANNUAL").replace(
        "$8.60 per user / month", "$1,000 per year User tier: 1 - 10"
    )
    offer = official.parse("atlassian.com", annual)[0]["offers"][0]
    assert offer["amount"] == "1000" and offer["unit"] == "team of 10"
    from market_research.reports.rates import chart_rates, prepare_rates

    rates, table = prepare_rates(
        official.parse("atlassian.com", annual.replace("1,000", "950")),
        ["ref"],
        "2026-12-30",
        "atlassian.com",
    )
    assert rates[0]["amount"] == "79.17" and rates[0]["unit"] == "team of 10"
    assert "950 ÷ 10 ÷ 12" in table[0][1]
    point = next(chart_rates([{"name": "Jira", "offers": rates}]))
    assert point["amount"] == "7.92" and point["unit"] == "user"
    assert not official.parse("atlassian.com", annual.replace("1 - 10", "11 - 20"))


def test_active_rate_only_and_currency_disclosure():
    card = official.parse("clickup.com", CLICK)[0]
    assert len(card["offers"]) == 1
    price = card["offers"][0]
    assert (
        price["amount"] == "8"
        and price["billing"] == "annual"
        and "inferred" in price["note"]
    )
    assert not official.parse("clickup.com", CLICK.replace("$ 8", "CAD $ 8"))


def test_direct_page_is_sufficient_and_links_to_source():
    profiles = {}
    for domain, html in [
        ("atlassian.com", JIRA),
        ("clickup.com", CLICK),
        ("trello.com", TRELLO),
    ]:
        profile = {"observed": "2026-12-30", "issues": [], "evidence": {}}
        collection.apply_pricing(profile, domain, official.parse(domain, html))
        assert profile["confidence"]["Pricing"]["score"] == 2
        profiles[domain] = profile
    draft = findings("test", profiles)
    bars = [v for v in draft.views if v.kind == "Price bars"]
    assert len(bars) == 1
    view = bars[0]
    assert sorted(view.values) == ["4", "6", "8", "8.60"]
    assert "inferred" in view.caption
    assert {b.billing for b in view.bars} == {"monthly", "annual"}
    assert len(view.figure().data[0].x) == 4
    assert all(official.URLS[d] in draft.markdown for d in profiles)
    assert html_report(draft).count(b'class="plotly-graph-div"') == 1


def test_static_fallback_never_follows_a_redirect(monkeypatch):
    monkeypatch.setattr(official, "interactive", lambda *args: [])

    def reply(request):
        assert str(request.url) == official.URLS["clickup.com"]
        return httpx.Response(
            302, headers={"Location": "https://clickup.com/blog/pricing"}
        )

    with (
        httpx.Client(transport=httpx.MockTransport(reply)) as client,
        pytest.raises(ConnectionError),
    ):
        official.fetch(client, "clickup.com", [])


def test_plan_categories_share_one_chart_without_inventing_missing_prices():
    profiles = {}
    for domain, markup in [
        (
            "clickup.com",
            CLICK + CLICK.replace("Core", "Business") + CLICK.replace("Core", "MAX"),
        ),
        ("trello.com", TRELLO + TRELLO.replace("Standard", "Premium")),
    ]:
        profile = {"observed": "2026-12-30", "issues": [], "evidence": {}}
        collection.apply_pricing(profile, domain, official.parse(domain, markup))
        profiles[domain] = profile
    (view,) = findings("test", profiles).views
    assert [b.category for b in view.bars] == ["Entry"] * 3 + ["Advanced"] * 3 + ["Max"]
    assert view.bars[-1].billing == "annual"
    trace = view.figure().data[0]
    assert trace.marker.color[0] == trace.marker.color[-1]
    assert set(trace.marker.pattern.shape) == {"", "/"}
    for bar, label in zip(view.bars, trace.text, strict=True):
        if bar.billing == "annual":
            assert "/mo avg." in label and "billed annually" in label
        else:
            assert "/mo" in label and "billed monthly" in label and "avg." not in label


def test_matrix_combines_official_inclusions_with_product_evidence():
    html = (
        CLICK
        + """<main>
    <div><h3>Includes:</h3><ul><li>Reports and dashboards</li>
    <li>No time tracking</li></ul></div>
    <nav><ul><li>Templates</li></ul></nav>
    <table><tr><th>Features</th><th>Free</th><th>Enterprise</th></tr>
    <tr><th>Board view</th><td>False</td><td>True</td></tr>
    <tr><th>Automation</th><td>Trial</td><td>Included</td></tr>
    <tr><th>Gantt</th><td>Trial</td><td>Not included</td></tr>
    <tr><th>Forms</th><td>Free checked</td><td>Enterprise</td></tr>
    <tr><th>Checklists coming soon</th><td>True</td><td>True</td></tr>
    </table></main>"""
    )
    product = {
        "url": "https://clickup.com/features",
        "quote": "Reporting and custom fields",
    }
    profile = {
        "observed": "2026-12-30",
        "issues": [],
        "evidence": {"Core features": product},
    }
    records = official.parse("clickup.com", html)
    collection.apply_pricing(profile, "clickup.com", records)
    profiles = {
        "clickup.com": profile,
        "trello.com": {
            "observed": "2026-12-30",
            "issues": [],
            "evidence": {
                "Core features": {
                    "url": "https://trello.com/features",
                    "quote": "Boards and reporting",
                }
            },
        },
    }
    draft = findings("test", profiles)
    assert draft.records[0]["features"] == [
        "automations",
        "boards",
        "custom fields",
        "dashboards",
        "forms",
        "reporting",
    ]
    (view,) = draft.views
    assert (
        official.URLS["clickup.com"] in view.caption and product["url"] in view.caption
    )
    fig = view.figure()
    assert fig.layout.xaxis.side == "top"
    matrix = fig.data[0]
    assert list(matrix.y[:2]) == ["Boards", "Reporting"]
    assert view.labels == ("Asana", "ClickUp", "Trello")
    assert "✓" in matrix.text[2][1] and "!" in matrix.text[2][2]
    assert "Documented in sources" in matrix.customdata[2][1]
    assert all(color == "rgba(0,0,0,0)" for _, color in matrix.colorscale)
    assert "No supporting evidence" in matrix.customdata[2][2]
    assert "Unconfirmed" in fig.layout.annotations[0].text
    assert "unconfirmed" in view.caption
    collection.apply_pricing(profile, "clickup.com", [])
    assert profile["support"]["Core features"] == [product]


def test_asana_plan_cards_and_target_comparison():
    markup = """<main>
    <article><div><h3>Personal</h3></div>$0 Free forever Sign up<ul><li>2 users</li><li>Board view</li></ul></article>
    <article><div><h3>Starter</h3></div>$10.99 Per user, per month billed annually. $13.49 billed monthly Sign up
    <ul><li>Gantt views</li><li>Automations</li><li>Forms trial</li></ul></article>
    <article><div><h3>Advanced</h3></div>$24.99 Per user, per month billed annually Sign up</article>
    </main>"""
    cards = official.parse("asana.com", markup)
    assert [
        (o["plan"], o["billing"], o["amount"]) for c in cards for o in c["offers"]
    ] == [
        ("starter", "annual", "10.99"),
        ("starter", "monthly", "13.49"),
        ("advanced", "annual", "24.99"),
    ]
    assert not any(
        o
        for c in official.parse("asana.com", markup.replace("$", "CAD $"))
        for o in c["offers"]
    )
    profiles = {}
    for domain, html in [("asana.com", markup), ("trello.com", TRELLO)]:
        profile = {"observed": "2026-12-30", "issues": [], "evidence": {}}
        collection.apply_pricing(profile, domain, official.parse(domain, html))
        profiles[domain] = profile
    draft = findings("test", profiles)
    assert draft.domains == ("trello.com",)
    assert "| Asana | Starter · USD 10.99" in draft.markdown
    matrix = next(v for v in draft.views if v.kind == "Feature matrix")
    assert matrix.labels == ("Asana", "Trello")
    assert "gantt" in matrix.values[0] and "forms" not in matrix.values[0]
    bars = next(v for v in draft.views if v.kind == "Price bars")
    assert {b.vendor for b in bars.bars} == {"Asana", "Trello"}
    assert "USD 4 versus USD 10.99" in draft.markdown
    assert "https://asana.com/pricing" in bars.caption
    profiles["asana.com"] = {"observed": None, "issues": [], "evidence": {}}
    missing = findings("missing", profiles)
    assert "10.99" not in missing.markdown and not missing.views
