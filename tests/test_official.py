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
