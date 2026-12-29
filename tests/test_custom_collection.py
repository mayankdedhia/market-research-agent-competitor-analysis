import json
from datetime import UTC, date, datetime, timedelta
from threading import Barrier

import pytest
from pydantic import HttpUrl

from market_research import collection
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
