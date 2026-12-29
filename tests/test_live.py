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
        Budget(tmp_path / "ledger", "1.01")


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
