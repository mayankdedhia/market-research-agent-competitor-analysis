import json

import pytest

from market_research import collection, official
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
        return [
            {
                "kind": kind,
                "text": "Task boards. For agile software teams. Released new sprint boards.",
                "url": "https://trello.com/" + kind,
                "published": str(today),
            }
        ]

    def fetch(client, domain, diagnostics):
        searches.append(("pricing", 0))
        return [official.record(domain, "Pricing", PRICE, list(offers(PRICE)))]

    monkeypatch.setattr(collection, "fetch_prices", fetch)
    monkeypatch.setattr(collection, "search", search)
    return searches


def answer():
    return {
        "Core features": {"id": 0, "passage": 0},
        "Positioning": {"id": 0, "passage": 1},
        "Target audience": {"id": 0, "passage": 1},
        "Recent news": {"id": 1, "passage": 2},
    }


def test_conflicting_official_rates_never_trigger_snippet_search(agent, monkeypatch):
    def fetch(client, domain, diagnostics):
        return [
            official.record(domain, "Pricing", quote, list(offers(quote)))
            for quote in (PRICE, PRICE.replace("8", "9"))
        ]

    def complete(*args, **kwargs):
        assert "Pricing" not in json.loads(args[-1])["requested_fields"]
        return json.dumps(answer())

    monkeypatch.setattr(collection, "fetch_prices", fetch)
    monkeypatch.setattr(collection, "complete", complete)
    profile = collection.collect("trello.com", lambda step: None)
    assert agent == [("product", 0), ("news", 0)]
    draft = collection.findings("run", {"trello.com": profile})
    assert "Conflicting prices" in draft.markdown and not draft.records[0]["offers"]
    assert "USD 9" in draft.markdown and "USD 8" in draft.markdown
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

    monkeypatch.setattr(collection, "complete", complete)
    profile = collection.collect("trello.com", lambda step: None)
    assert requests == [list(collection.FIELDS[1:]), ["Recent news"]]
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
        'Premium · USD 12.50 per user per month · monthly billing [[1]](https://trello.com/pricing "Source 1")'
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


def test_annual_total_and_monthly_equivalent_share_only_annual_commitment():
    annual = PRICE.replace("month", "year")
    items = [source("pricing"), source("faq", annual.replace("8", "96"))]
    assert not reconcile(items)
    for wrong in ("99", "96.01"):
        issues = reconcile(
            [source("pricing"), source("faq", annual.replace("8", wrong))]
        )
        assert any("Conflicting" in issue for issue in issues)
    assert terms("Standard USD 96 per user per year billed monthly")[0] is None


def test_wrong_pricing_page_excluded():
    item = official.record("trello.com", "Pricing", PRICE, list(offers(PRICE)))
    for url in (
        "https://trello.com/blog/pricing",
        "https://trello.com.example/en-US/pricing",
        "https://community.trello.com/en-US/pricing",
    ):
        profile = {"issues": [], "evidence": {}}
        collection.apply_pricing(profile, "trello.com", [{**item, "url": url}])
        assert not profile["prices"] and profile["pricing_issues"]


def test_entry_comparison_preserves_conflicts_and_original_quotes():
    from market_research.asana import SCOPE
    from market_research.reports.exports import html_report

    def profile(domain, annual, monthly):
        items = [
            {
                "url": f"https://{domain}/{path}",
                "quote": annual + f" (USD {rate} per month billed monthly)",
            }
            for path, rate in zip(["pricing", "faq"], monthly, strict=True)
        ]
        issues = reconcile(items)
        return {
            "observed": "2026-12-30",
            "prices": items,
            "issues": issues,
            "pricing_issues": issues,
            "evidence": {"Pricing": items[0]},
        }

    profiles = {
        "trello.com": profile(
            "trello.com",
            "Standard USD 96 per user per year billed annually",
            ["10", "12"],
        ),
        "clickup.com": profile(
            "clickup.com",
            "Unlimited USD 9 per user per month billed annually",
            ["11", "11"],
        ),
        "atlassian.com": {"observed": None, "issues": [], "evidence": {}},
    }
    draft = collection.findings("run", profiles)
    assert "96 ÷ 12" in draft.records[0]["price_lines"][0][1]
    assert "Conflicting" in draft.markdown
    assert "| Jira | Unknown |" in draft.markdown
    assert len(draft.views) == 1
    view = draft.views[0]
    assert set(view.labels) == {"Trello · Standard", "ClickUp · Unlimited"}
    assert (
        set(view.values) == {"8.00", "9", "11"}
        and "annual billing" in view.caption.lower()
    )
    assert b"Pricing by plan" not in html_report(draft)
    assert "## Pricing by plan" not in draft.markdown
    tables = collection.findings(
        "run", profiles, spec=SCOPE.model_copy(update={"display": "Tables only"})
    )
    assert not tables.views and "## Pricing by plan" not in tables.markdown
    assert "| Product | Pricing |" in tables.markdown
    profiles["clickup.com"] = profile(
        "clickup.com", "Premium USD 9 per user per month billed annually", ["11", "11"]
    )
    assert not collection.findings("run", profiles).views


def test_prices_survive_unavailable_model(agent, monkeypatch):
    monkeypatch.setattr(collection, "complete", lambda *a, **kw: "bad JSON")
    profile = collection.collect("trello.com", lambda step: None)
    assert profile["confidence"]["Pricing"]["score"] == 2
    assert len(profile["prices"]) == 1
    assert len(agent) == 3


def test_enterprise_annual_total_overrides_parent_monthly_basis():
    quote = "Enterprise $17.50USD Per user/month - billed annually ($210.00 annual price per user)"
    items = [source("pricing", quote), source("en/pricing", quote)]
    assert not reconcile(items)
    assert [o["period"] for o in items[0]["offers"]] == ["month", "year"]
    assert any(
        "Conflicting" in issue
        for issue in reconcile([source("pricing", quote.replace("210.00", "211.00"))])
    )
    incomplete = next(
        offers(
            "Enterprise Per user/month - billed annually ($210.00 annual price per user)"
        )
    )
    assert incomplete["period"] == "year" and incomplete["currency"] is None
