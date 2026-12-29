import json

import pytest

from market_research import collection
from market_research.pricing import offers, reconcile, terms

PRICE = "Standard USD 8 per user per month billed annually"


def source(path, excerpt=PRICE):
    return {"url": "https://trello.com/" + path, "quote": excerpt, "published": None}


def test_comparable_offers():
    offers = [
        source("pricing"),
        source("faq", "Standard US$8.00/user/month billed yearly"),
    ]
    assert not reconcile(offers)
    assert offers[0]["terms"] == {
        "plan": "standard",
        "currency": "USD",
        "amount": "8",
        "unit": "user",
        "period": "month",
        "billing": "annual",
    }
    assert (
        "Only one source"
        in reconcile([source("pricing"), source("pricing/?campaign=1")])[0]
    )


@pytest.mark.parametrize(
    "variant",
    [
        PRICE.replace("Standard", "Premium"),
        PRICE.replace("annually", "monthly"),
        PRICE.replace("month", "year"),
        PRICE.replace("user", "seat"),
    ],
)
def test_incompatible_variants(variant):
    issues = reconcile([source("pricing"), source("faq", variant.replace("8", "99"))])
    assert "Different plans" in issues[0]
    assert "Conflicting" not in str(issues)


@pytest.mark.parametrize(
    "excerpt",
    [
        PRICE.replace("USD", "$"),
        PRICE.replace("Standard", ""),
        PRICE.replace("per month", ""),
        PRICE + " for 10 seats",
        PRICE.replace("8", "8.999"),
        "Starting from " + PRICE,
    ],
)
def test_incomplete_or_ambiguous(excerpt):
    assert terms(excerpt)[0] is None


@pytest.fixture
def agent(monkeypatch, tmp_path):
    env = {
        "TAVILY_API_KEY": "fake",
        "OPENROUTER_API_KEY": "fake",
        "OPENROUTER_TEST_BUDGET_USD": "1",
    }
    monkeypatch.setattr(collection, "dotenv_values", lambda *a, **kw: env)
    monkeypatch.setattr(collection, "ROOT", tmp_path)
    searches = []

    def search(client, env, fit, kind, attempt, today, diagnostics, fields):
        searches.append((kind, attempt))
        if kind == "pricing":
            return [
                {
                    "kind": "pricing",
                    "url": item["url"],
                    "text": item["quote"],
                    "published": None,
                }
                for item in [
                    source("pricing"),
                    source("faq", PRICE.replace("8", "9") if not attempt else PRICE),
                ]
            ]
        return [
            {
                "kind": kind,
                "text": "Task boards. For agile software teams. Released new sprint boards.",
                "url": "https://trello.com/" + kind,
                "published": str(today),
            }
        ]

    monkeypatch.setattr(collection, "search", search)
    return searches


def answer():
    return {
        "Pricing": [
            {"id": 0, "passage": 0},
            {"id": 1, "passage": 0},
        ],
        "Core features": {"id": 2, "passage": 0},
        "Positioning": {"id": 2, "passage": 1},
        "Recent news": {"id": 3, "passage": 2},
    }


def test_only_conflicting_price_retried(agent, monkeypatch):
    requests = []

    def complete(*args, **kwargs):
        assert not kwargs["retry_transport"]
        requests.append(json.loads(args[-1])["requested_fields"])
        raw = answer()
        return json.dumps(raw)

    monkeypatch.setattr(collection, "complete", complete)
    profile = collection.collect("trello.com", lambda step: None)
    assert requests == [list(collection.FIELDS), ["Pricing"]]
    assert agent == [("pricing", 0), ("product", 0), ("news", 0), ("pricing", 1)]
    draft = collection.findings("run", {"trello.com": profile})
    assert "Conflicting prices" in draft.markdown
    assert "USD 9" in draft.markdown and "USD 8" in draft.markdown
    assert "https://trello.com/faq" in draft.markdown
    assert "https://trello.com/pricing" in draft.markdown
    assert "Task boards" in draft.markdown


def test_extraction_failure_reuses_pages(agent, monkeypatch):
    replies = iter(["bad JSON", json.dumps(answer())])
    monkeypatch.setattr(collection, "complete", lambda *args, **kwargs: next(replies))
    profile = collection.collect("trello.com", lambda step: None)
    assert len(agent) == 3
    assert set(profile["evidence"]) == set(collection.FIELDS)


def test_news_only_retry_preserves_other_fields(agent, monkeypatch):
    requests = []

    def complete(*args, **kwargs):
        request = json.loads(args[-1])
        requests.append(request["requested_fields"])
        if len(requests) == 1:
            raw = answer()
            raw.pop("Recent news")
            return json.dumps(raw)
        assert len(request["pages"]) == 1
        return json.dumps({"Recent news": {"id": 0, "passage": 2}})

    original = collection.search

    def matching_prices(*args):
        pages = original(*args)
        if pages[0]["kind"] == "pricing":
            pages[1]["text"] = PRICE
        return pages

    monkeypatch.setattr(collection, "search", matching_prices)
    monkeypatch.setattr(collection, "complete", complete)
    profile = collection.collect("trello.com", lambda step: None)
    assert requests == [list(collection.FIELDS), ["Recent news"]]
    assert agent == [("pricing", 0), ("product", 0), ("news", 0), ("news", 1)]
    assert not profile["issues"]
    assert set(profile["evidence"]) == set(collection.FIELDS)


def test_tier_and_billing_split_with_cited_export():
    quote = (
        "Standard $5USD per user/month if billed annually ($6 billed monthly) "
        "Premium USD 10 per user per month billed annually (USD 12.50 billed monthly)"
    )
    items = [source("pricing", quote), source("plans", quote)]
    issues = reconcile(items)
    assert not any("Conflicting" in error or "Only one" in error for error in issues)
    assert [(r["plan"], r["amount"], r["billing"]) for r in items[0]["offers"]] == [
        ("standard", "5", "annual"),
        ("standard", "6", "monthly"),
        ("premium", "10", "annual"),
        ("premium", "12.50", "monthly"),
    ]
    assert all(
        r["unit"] == "user" and r["period"] == "month" and r["currency"] == "USD"
        for r in items[0]["offers"]
    )
    draft = collection.findings(
        "test",
        {
            "trello.com": {
                "observed": "2026-12-30",
                "issues": issues,
                "prices": items,
                "evidence": {"Pricing": items[0]},
            }
        },
    )
    assert (
        "Premium · USD 12.50 per user per month · monthly billing [Source 1](https://trello.com/pricing)"
        in draft.markdown
    )


def test_ambiguous_currency_and_volume_do_not_leak_across_tiers():
    rates = list(
        offers(
            "At 100 users, Standard costs $9.05 per user per month and Premium $18.30."
        )
    )
    assert len(rates) == 2
    assert rates[1]["unit"] is None and rates[1]["period"] is None
    assert all(
        "offer conditions" in r["gaps"] and "currency" in r["gaps"] for r in rates
    )
    rates = list(
        offers(
            "Core: $9 per user per month, billed yearly - Business: $17 per user per month, billed yearly ($25 billed monthly)"
        )
    )
    assert [r["plan"] for r in rates] == ["core", "business", "business"]
    assert all(r["currency"] is None for r in rates)


def test_conflicting_alternate_billing_only():
    items = [
        source("tier", PRICE + " ($10 billed monthly)"),
        source("faq", PRICE + " ($12 billed monthly)"),
    ]
    conflicts = [issue for issue in reconcile(items) if "Conflicting" in issue]
    assert len(conflicts) == 1 and "monthly billing" in conflicts[0]


@pytest.mark.parametrize(
    "benefit",
    [
        "unlimited boards",
        "unlimited automation",
        "unlimited custom fields",
        "premium support",
        "enterprise security",
    ],
)
def test_benefits_are_not_tiers(benefit):
    quote = f"Standard includes {benefit} for USD 5 per user per month billed annually."
    assert [r["plan"] for r in offers(quote)] == ["standard"]
    assert not list(offers(f"Get {benefit} for $5 a month."))


def test_unlimited_tier_and_reference_prices():
    assert (
        terms("Unlimited plan: USD 9 per user per month billed yearly")[0]["plan"]
        == "unlimited"
    )
    rates = list(offers("Core $9 Regular price $12 user / mo billed yearly"))
    assert rates[1]["reference"]
    assert all("promotional or reference price" in r["gaps"] for r in rates)
    monthly = next(
        offers("Standard per user/month if billed annually ($6 billed monthly)")
    )
    assert monthly["billing"] == "monthly" and monthly["currency"] is None
