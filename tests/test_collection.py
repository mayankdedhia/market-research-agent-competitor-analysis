import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from threading import Barrier, Event

import pytest

from market_research import Research, collection, official, service

DOMAINS = ("trello.com", "atlassian.com", "clickup.com")


def test_parallel_progress_review_and_restart(tmp_path, monkeypatch):
    barrier = Barrier(5, timeout=5)
    release = Event()
    calls = []

    def collect(domain, update):
        calls.append(domain)
        update("pricing")
        barrier.wait()
        assert release.wait(5)
        return {"observed": "2026-12-30", "evidence": {}, "issues": []}

    monkeypatch.setattr(service, "collect", collect)
    with Research(tmp_path) as db:
        with pytest.raises(ValueError):
            db.confirm_shortlist([DOMAINS[0]] * 3)
        key = db.confirm_shortlist(DOMAINS)
    with Research(tmp_path) as db, ThreadPoolExecutor() as pool:
        assert db.scope(key).spending_cap == 0.08
        assert tuple(db.progress(key)) == ("asana.com", *DOMAINS)
        task = pool.submit(db.execute, db.claim())
        barrier.wait()
        with Research(tmp_path) as reader:
            assert reader.jobs()[0]["status"] == "running"
            assert not reader.pending()
        release.set()
        assert task.result(timeout=5)
    with Research(tmp_path) as db:
        assert list(db.progress(key).values()) == ["needs review"] * 4
        draft = db.review(key)
        assert draft.domains == DOMAINS
        assert draft.markdown.count("Missing evidence") == 3
        assert "| Asana | Unknown | Unknown | Unknown |" in draft.markdown
        revised = db.decide(draft, "revise", "Investigate the gaps.")
        assert revised.domains == DOMAINS and revised.version == 2
        db.decide(revised, "approve")
    with Research(tmp_path) as db:
        assert db.download(key) == revised.markdown.encode()
        assert tuple(db.progress(key)) == ("asana.com", *DOMAINS)
        assert sorted(calls) == sorted(("asana.com", *DOMAINS))


def test_cancel_discards_late_results(tmp_path, monkeypatch):
    barrier = Barrier(5, timeout=5)
    release = Event()

    def collect(domain, update):
        barrier.wait()
        release.wait(5)
        return {"evidence": {}}

    monkeypatch.setattr(service, "collect", collect)
    with Research(tmp_path) as db, ThreadPoolExecutor() as pool:
        key = db.confirm_shortlist(DOMAINS)
        task = pool.submit(db.execute, db.claim())
        barrier.wait()
        with Research(tmp_path) as other:
            other.cancel(key)
        release.set()
        assert not task.result(timeout=5)
        assert not db.progress(key) and not db.pending()


def test_agent_grounding(monkeypatch, tmp_path):
    env = {
        "TAVILY_API_KEY": "fake",
        "OPENROUTER_API_KEY": "fake",
        "OPENROUTER_TEST_BUDGET_USD": "1",
    }
    monkeypatch.setattr(collection, "dotenv_values", lambda *a, **kw: env)
    monkeypatch.setattr(collection, "ROOT", tmp_path)
    today = datetime.now(UTC).date().isoformat()
    quotes = [
        "Standard $5 billed annually",
        "Visual boards and task cards",
        "Built for small teams",
        "Released mobile boards",
    ]

    def search(client, url, key, payload, **kwargs):
        if payload.get("topic") == "news":
            return {
                "results": [
                    {
                        "url": "https://news.example/story",
                        "published_date": today,
                        "title": "Trello",
                        "content": quotes[3],
                    }
                ]
            }
        assert payload["include_domains"] == ["trello.com"]
        return {
            "results": [
                {
                    "url": "https://trello.com/pricing",
                    "title": "Trello",
                    "content": " | ".join(quotes[:3]),
                }
            ]
        }

    monkeypatch.setattr(collection, "post", search)
    monkeypatch.setattr(
        collection,
        "fetch_prices",
        lambda *a: [official.record("trello.com", "Pricing", quotes[0], [])],
    )
    raw = {
        field: {"id": i, "passage": q}
        for field, i, q in zip(
            collection.FIELDS, [0, 0, 0, 1, 0], [1, 2, 3, 1, 3], strict=True
        )
    }
    monkeypatch.setattr(collection, "complete", lambda *args, **kw: json.dumps(raw))
    steps = []
    profile = collection.collect("trello.com", steps.append)
    assert steps == [
        "pricing",
        "product",
        "news",
        "checking evidence",
    ]
    assert tuple(profile["evidence"]) == collection.FIELDS
    assert "No complete paid rate" in profile["issues"][0]
    raw["Pricing"]["quote"] = "Fabricated $99"
    raw["Core features"]["id"] = 1
    assert set(collection.collect("trello.com", steps.append)["evidence"]) == {
        "Pricing",
        "Positioning",
        "Recent news",
        "Target audience",
    }


def test_reject_wrong_host_and_undated_or_stale_news():
    today = date(2026, 12, 30)
    fit = collection.BY_DOMAIN["trello.com"]
    item = {"url": "https://trello.com.example/article", "title": "Trello"}
    data = {"results": [item]}
    assert not list(collection.sources(data, "product", fit, today))
    for days in (None, -1, 90):
        if days is not None:
            item["published_date"] = str(today - timedelta(days=days))
        assert not list(collection.sources(data, "news", fit, today))


def test_recovered_branch_does_not_repeat_charges(tmp_path, monkeypatch):
    calls = []

    def collect(domain, update):
        calls.append(domain)
        return {"observed": "2026-12-30", "evidence": {}, "issues": []}

    monkeypatch.setattr(service, "collect", collect)
    with Research(tmp_path) as db:
        key = db.confirm_shortlist(DOMAINS)
        stale = db.claim()
        with db.db:
            db.db.execute(
                "UPDATE competitors SET stage='pricing' WHERE domain=?", (DOMAINS[0],)
            )
            db.db.execute("UPDATE jobs SET lease_until=started WHERE id=?", (key,))
    with Research(tmp_path) as db:
        assert not db.execute(stale)
        assert db.execute(db.claim())
        assert sorted(calls) == sorted(("asana.com", *DOMAINS[1:]))
        draft = db.review(key)
        assert "Collection interrupted" in draft.markdown
        db.decide(draft, "reject")
        assert not db.progress(key)


def test_partial_provider_outage_reaches_review(tmp_path, monkeypatch):
    env = {
        "TAVILY_API_KEY": "fake",
        "OPENROUTER_API_KEY": "fake",
        "OPENROUTER_TEST_BUDGET_USD": "1",
    }
    monkeypatch.setattr(collection, "dotenv_values", lambda *a, **kw: env)
    monkeypatch.setattr(collection, "ROOT", tmp_path)

    def search(client, url, key, payload, **kwargs):
        if payload.get("topic") == "news":
            raise ConnectionError("unavailable")
        domain = payload["include_domains"][0]
        name = collection.BY_DOMAIN[domain].name
        return {
            "results": [
                {
                    "url": f"https://{domain}/product",
                    "title": name,
                    "content": "Built for small teams",
                }
            ]
        }

    def extract(*args, **kwargs):
        return json.dumps({"Positioning": {"id": 0, "passage": 1}})

    monkeypatch.setattr(collection, "post", search)
    monkeypatch.setattr(collection, "complete", extract)
    monkeypatch.setattr(collection, "fetch_prices", lambda *a: [])
    with Research(tmp_path) as db:
        key = db.confirm_shortlist(DOMAINS)
        monkeypatch.setattr(collection, "collect_share", lambda *args: None)
        assert db.execute(db.claim())
        draft = db.review(key)
        assert draft.markdown.count("Search unavailable for news.") == 4
        assert (
            "Built for small teams" in draft.markdown
            and "**Target audience** · small teams" in draft.markdown
        )
        assert draft.markdown.count("No verified news") == 4
        for domain in ("asana.com", *DOMAINS):
            assert f"https://{domain}/product" in draft.markdown
        assert not db.saved()


def test_recover_stale_sample_worker_counter(tmp_path, monkeypatch):
    monkeypatch.setattr(collection, "dotenv_values", lambda *a, **kw: {})
    with Research(tmp_path) as db:
        key = db.confirm_shortlist(DOMAINS)
        with db.db:
            db.db.execute(
                "UPDATE jobs SET status='failed',completed=3 WHERE id=?", (key,)
            )
        assert db.jobs()[0]["completed"] == 0
        db.retry(key)
        assert db.execute(db.claim())
        assert db.jobs()[0]["completed"] == 4
        assert db.review(key).domains == DOMAINS
