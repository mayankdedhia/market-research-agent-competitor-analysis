import json
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest

from market_research.live import MODEL, ROUTER, Budget, post, search_asana
from market_research.providers import ADAPTERS


def test_reserve_across_connections(tmp_path):
    def attempt(_):
        try:
            Budget(tmp_path / "ledger", "0.02").reserve()
            return True
        except RuntimeError:
            return False

    with ThreadPoolExecutor(4) as pool:
        assert sum(pool.map(attempt, range(8))) == 2
    with pytest.raises(ValueError):
        Budget(tmp_path / "ledger", "2.01")


def test_timeout_consumes_reservation(tmp_path, monkeypatch):
    monkeypatch.setattr("market_research.live.sleep", lambda _: None)
    attempts = []

    def timeout(req):
        attempts.append(req)
        raise httpx.ReadTimeout("timeout")

    with (
        httpx.Client(transport=httpx.MockTransport(timeout)) as client,
        pytest.raises(RuntimeError, match="exhausted"),
    ):
        post(client, ROUTER, "mock", {}, Budget(tmp_path / "ledger", "0.01"))
    assert len(attempts) == 1


def test_partial_live_with_simulated_transport(tmp_path, capsys):
    env = {
        "OPENROUTER_MODEL": MODEL,
        "OPENROUTER_API_KEY": "model-secret",
        "CONTEXT_API_KEY": "context-secret",
        "EXA_API_KEY": "exa-secret",
    }
    urls = []

    def handler(req):
        urls.append(str(req.url))
        if req.url == ROUTER:
            assert req.headers["Authorization"] == "Bearer model-secret"
            assert json.loads(req.content)["max_tokens"] == 700
            body = (
                {"market": "collaboration"}
                if len(urls) == 1
                else {
                    "candidates": [
                        {"name": "Linear", "sources": [0, 1, 100]},
                        {"name": "Invented", "sources": [1]},
                    ]
                }
            )
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": json.dumps(body)}}],
                    "usage": {"cost": 0.0003},
                },
            )
        if req.url == ADAPTERS["Context"].endpoint:
            assert req.headers["Authorization"] == "Bearer context-secret"
            return httpx.Response(401, text="context-secret")
        assert req.url == ADAPTERS["Exa"].endpoint
        assert (
            req.headers["x-api-key"] == "exa-secret"
            and "authorization" not in req.headers
        )
        return httpx.Response(
            200,
            json={
                "results": [{"url": "https://test.example", "title": "Linear vs Asana"}]
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        leads, mentions, providers = search_asana(
            client, env, Budget(tmp_path / "ledger", "0.02")
        )
        assert leads == [("Linear", [1])]
        assert mentions == {"Linear": ("Exa",)}
        assert providers == ("Exa",)
    assert len(urls) == 4 and "secret" not in capsys.readouterr().out


def test_highlights_and_literal_mentions():
    from market_research.live import grounded_leads

    pages = ADAPTERS["Context"].parse(
        {
            "results": [
                {
                    "url": "https://journal.example",
                    "highlights": ["Asana vs Jira", "Compare ClickUp."],
                }
            ]
        }
    )
    raw = json.dumps(
        {
            "candidates": [
                {"name": name, "sources": [1]}
                for name in ("Asana", "Jira", "jira", "Click", "ClickUp")
            ]
        }
    )
    assert list(grounded_leads(raw, pages)) == [("Jira", [1]), ("ClickUp", [1])]


def test_retry_metering(tmp_path, monkeypatch):
    import sqlite3

    monkeypatch.setattr("market_research.live.sleep", lambda _: None)
    responses = iter(
        [httpx.Response(429), httpx.Response(200, json={"usage": {"cost": 0.00025}})]
    )
    path = tmp_path / "ledger"
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: next(responses))
    ) as client:
        post(client, ROUTER, "mock", {}, Budget(path, "0.02"))
    with sqlite3.connect(path) as db:
        assert db.execute(
            "select reserved,cost from attempts order by rowid"
        ).fetchall() == [(10000, None), (10000, "0.00025")]


def test_three_providers_keep_separate_evidence(tmp_path):
    env = {
        "OPENROUTER_MODEL": MODEL,
        "OPENROUTER_API_KEY": "mock",
        "TAVILY_API_KEY": "t-secret",
        "CONTEXT_API_KEY": "c-secret",
        "EXA_API_KEY": "e-secret",
    }
    queries = []

    def handler(req):
        body = json.loads(req.content)
        if req.url == ROUTER:
            output = (
                {"market": "tasks"}
                if not queries
                else {
                    "candidates": [
                        {"name": name, "sources": [1]} for name in ("Trello", "Jira")
                    ]
                }
            )
            return httpx.Response(
                200, json={"choices": [{"message": {"content": json.dumps(output)}}]}
            )
        queries.append(body["query"])
        if req.url == ADAPTERS["Tavily"].endpoint:
            assert req.headers["authorization"] == "Bearer t-secret"
            assert body == {"query": queries[0], "max_results": 10}
            row = {"content": "Trello"}
        elif req.url == ADAPTERS["Context"].endpoint:
            row = {"description": "Jira"}
        else:
            row = {"text": "Jira and Trello"}
        return httpx.Response(
            200, json={"results": [{"url": "https://same.example", **row}]}
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        leads, mentions, providers = search_asana(
            client, env, Budget(tmp_path / "ledger", "0.04")
        )
    assert len(queries) == 3 and len(set(queries)) == 1
    assert providers == ("Tavily", "Context", "Exa")
    assert mentions == {"Trello": ("Tavily", "Exa"), "Jira": ("Context", "Exa")}
    assert leads == [("Trello", [1, 3]), ("Jira", [2, 3])]


def test_malformed_item_preserves_valid_leads():
    from market_research.live import grounded_leads

    pages = ADAPTERS["Tavily"].parse(
        {"results": [{"url": "https://test.example", "content": "Jira"}]}
    )
    invalid = {"name": "Fake!", "sources": [1]}
    assert list(
        grounded_leads(
            json.dumps({"candidates": [invalid, {"name": "Jira", "sources": [1]}]}),
            pages,
        )
    ) == [("Jira", [1])]
    with pytest.raises(ValueError):
        list(grounded_leads(json.dumps({"candidates": [invalid]}), pages))


def test_raised_cap_keeps_prior_fixed_reservations(tmp_path):
    path = tmp_path / "ledger"
    original = Budget(path, "1.00")
    for _ in range(100):
        original.record(original.reserve(), "0.0001")
    with pytest.raises(RuntimeError, match="exhausted"):
        original.reserve()

    raised = Budget(path, "2.00")
    for _ in range(100):
        raised.reserve()
    with pytest.raises(RuntimeError, match="exhausted"):
        raised.reserve()
