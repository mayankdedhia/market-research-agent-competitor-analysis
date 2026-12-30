from time import monotonic, sleep

import pytest
from streamlit.testing.v1 import AppTest


def click(app, label):
    next(b for b in app.button if b.label == label).click().run()
    deadline = monotonic() + 5
    while any(b.label == "All requests" for b in app.button) and monotonic() < deadline:
        sleep(0.05)
        app.run()
    assert not app.exception


def assert_neutral_plan(app):
    labels = [w.label for w in [*app.selectbox, *app.multiselect]]
    assert not {
        "Who will read this brief?",
        "Primary reader",
        "Additional stakeholders",
        "Additional sections",
    }.intersection(labels)
    for caption in app.caption:
        if caption.value.startswith(("Suggested ·", "Provided ·", "Edited ·")):
            assert "audience" not in caption.value
    for widget in [*app.text, *app.caption, *app.markdown, *app.text_area]:
        assert not any(
            term in widget.value.lower()
            for term in ("stakeholder", "executive", "reader", "founder")
        )


def test_offline_app(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_DIR", str(tmp_path))
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    click(app, "Try Canvasport sample")
    assert_neutral_plan(app)
    click(app, "Confirm and start")
    sources = next(e for e in app.expander if e.label == "Sources")
    assert "### Source 1" in sources.markdown[0].value
    app.text_area[0].set_value("Run a trial.").run()
    assert next(b for b in app.button if b.label == "Approve and save").disabled
    click(app, "Apply revision")
    assert app.text_area[0].value == "Run a trial."
    click(app, "Approve and save")
    assert len(app.get("download_button")) == 1
    click(app, "New research")
    click(app, "Try Canvasport sample")
    click(app, "Confirm and start")
    click(app, "Reject draft")
    assert app.text_input(key="request").value == ""


def test_statement_conflict(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_DIR", str(tmp_path))
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    app.text_input(key="request").set_value(
        "Canvasport in India for founders, exclude Teams, last 30 days"
    ).run()
    click(app, "Propose new plan")
    app.radio(key="mode").set_value("Edit statement").run()
    assert_neutral_plan(app)
    app.text_area[0].set_value(app.text_area[0].value.replace("India", "Canada")).run()
    assert (
        app.warning
        and next(b for b in app.button if b.label == "Confirm and start").disabled
    )
    click(app, "Use statement changes")
    app.radio(key="mode").set_value("Use a form · Edit fields").run()
    assert_neutral_plan(app)
    assert app.text_input(key="field_geography").value == "Canada"
    assert app.text_input(key="field_exclusions").value == "Teams"
    app.text_area(key="private_notes").set_value("private memo").run()
    app.radio(key="field_display").set_value("Tables only").run()
    click(app, "Confirm and start")
    assert b"private memo" not in (tmp_path / "research.sqlite").read_bytes()


def test_asana_review(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_DIR", str(tmp_path))
    monkeypatch.setattr("market_research.collection.dotenv_values", lambda *a, **kw: {})
    calls = []

    def search():
        calls.append(1)
        return {"Jira": ("Exa",), "New product": ("Exa",)}, ("Exa",)

    monkeypatch.setattr("market_research.asana_ui.refresh_asana", search)
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    click(app, "Asana discovery")
    assert_neutral_plan(app)
    click(app, "Search now")
    assert not calls
    for box in app.checkbox:
        if box.label in ("Jira", "ClickUp", "Trello"):
            box.check()
    app.run()
    click(app, "Confirm shortlist")
    assert not app.get("download_button")
    assert any("Missing evidence" in m.value for m in app.markdown)
    click(app, "Approve and save")
    assert app.get("download_button")
    click(app, "Asana discovery")
    next(b for b in app.checkbox if b.label.startswith("I authorize")).check()
    click(app, "Search now")
    assert calls == [1] and not app.success
    assert not any(b.label == "Confirm shortlist" for b in app.button)
    click(app, "Return to saved search")
    assert not app.success and calls == [1]


def test_format_preview(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_DIR", str(tmp_path))
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    click(app, "Try Canvasport sample")
    click(app, "Confirm and start")
    formats = next(w for w in app.multiselect if w.label == "Include with Markdown")
    formats.set_value(["HTML", "Tables ZIP"]).run()
    assert next(b for b in app.button if b.label == "Approve and save").disabled
    click(app, "Preview selected files")
    click(app, "Approve and save")
    assert len(app.get("download_button")) == 3


def test_product_search(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_DIR", str(tmp_path))
    monkeypatch.setenv("TAVILY_API_KEY", "test")
    calls = []

    def post(client, endpoint, key, payload, retry_transport):
        calls.append(payload["query"])
        return {
            "results": [{"title": "Heated mask", "url": "https://example.org/mask"}]
        }

    monkeypatch.setattr("market_research.product_search.post", post)
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    app.text_input(key="request").set_value(
        "Search competitors of Eylys Eye Massager in India"
    ).run()
    click(app, "Propose new plan")
    assert not calls and not any(b.label == "Confirm and start" for b in app.button)
    app.radio(key="mode").set_value("Use a form · Edit fields").run()
    app.text_area(key="private_notes").set_value("secret").run()
    click(app, "Search the web")
    app.run()
    assert calls == ["Eylys Eye Massager competitors and alternatives India"]
    assert any(t.value == "Heated mask" for t in app.text)
    assert not any("Canvasport" in t.value for t in app.subheader)
    app.text_input(key="field_target").set_value("Different product").run()
    assert not any(t.value == "Heated mask" for t in app.text)


@pytest.mark.parametrize("count", [1, 2, 3])
def test_custom_review_and_download(tmp_path, monkeypatch, count):
    from dataclasses import replace

    from market_research.live_discovery import Review
    from notebooks.custom_replay import replay_custom

    monkeypatch.setenv("RESEARCH_DIR", str(tmp_path))
    approved, profiles = replay_custom("Physical product")
    monkeypatch.setattr(
        "market_research.discovery_ui.suggest",
        lambda plan, token: (
            replace(plan, spec=approved.spec, revision=plan.revision + 1),
            "",
        ),
    )
    monkeypatch.setattr(
        "market_research.discovery_ui.discover_live",
        lambda plan, token: Review(plan.confirm(token), approved.rivals, ()),
    )
    monkeypatch.setattr(
        "market_research.collection_ui.collect_custom",
        lambda selected, urls, retry: {
            name: profiles[name] for name in selected.product_names
        },
    )
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    app.text_input(key="request").set_value("Eylys Eye Massager in India").run()
    for step in (
        "Propose new plan",
        "Suggest product details",
        "Confirm scope and discover",
    ):
        click(app, step)
    app.multiselect[0].set_value([r.name for r in approved.rivals[:count]]).run()
    for step in (
        "Approve shortlist",
        "Confirm pages and collect",
        "Create review draft",
    ):
        click(app, step)
    assert any("Eylys Eye Massager" in m.value for m in app.markdown)
    assert not app.get("download_button")
    assert not any(e.label == "Change readers" for e in app.expander)
    assert not any(
        w.label in {"Primary reader", "Additional sections"}
        for w in [*app.selectbox, *app.multiselect]
    )
    assert len(app.session_state.approved_shortlist.rivals) == count
    app.text_area[0].set_value("Confirm local delivery.").run()
    click(app, "Apply revision")
    assert app.text_area[0].value == "Confirm local delivery."
    next(m for m in app.multiselect if m.label == "Include with Markdown").set_value(
        ["Tables ZIP"]
    ).run()
    click(app, "Preview selected files")
    click(app, "Approve and save")
    assert len(app.get("download_button")) == 2
    click(app, "Dashboard")
    click(app, next(b.label for b in app.button if b.label.startswith("Open brief ·")))
    assert len(app.get("download_button")) == 2
