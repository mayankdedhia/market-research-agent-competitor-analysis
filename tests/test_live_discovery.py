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
        "quote": f"{name} in India",
        "reason": "Comparable use",
        "product": 4,
        "buyer": 3,
        "region": 2,
    } | changes


def fixture(rows, provider="Exa"):
    page = Page(
        HttpUrl(f"https://{provider}.example"),
        "",
        ", ".join(f"{r['name']} in India" for r in rows),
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
                {"title": ", ".join(f"{n} in India" for n in NAMES), "url": url}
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
    assert next(
        b for b in app.button if b.label == "Approve three competitors"
    ).disabled
    app.multiselect[0].set_value(NAMES[1:]).run()
    click("Approve three competitors")
    assert [m.name for m in app.session_state.approved_shortlist.rivals] == NAMES[1:]
    collections = []

    retry_choices = []

    def collect(approved, urls, *, retry):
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
    click("Approve three competitors")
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


def test_insufficient_matches_show_disabled_approval(monkeypatch):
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
        approve = next(b for b in app.button if b.label == "Approve three competitors")
        assert approve.disabled == (count < 3)
        if count < 3:
            assert any(f"{count} of 3 required" in w.value for w in app.warning)
        assert "approved_shortlist" not in app.session_state
