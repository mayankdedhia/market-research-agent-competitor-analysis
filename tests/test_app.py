from time import monotonic, sleep

from streamlit.testing.v1 import AppTest


def click(app, label):
    next(b for b in app.button if b.label == label).click().run()
    deadline = monotonic() + 5
    while any(b.label == "All requests" for b in app.button) and monotonic() < deadline:
        sleep(0.05)
        app.run()
    assert not app.exception


def test_offline_app(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_DIR", str(tmp_path))
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    click(app, "Confirm and start")
    app.text_area[0].set_value("Run a trial.").run()
    assert next(b for b in app.button if b.label == "Approve and save").disabled
    click(app, "Apply revision")
    assert app.text_area[0].value == "Run a trial."
    click(app, "Approve and save")
    assert len(app.get("download_button")) == 1
    click(app, "New research")
    click(app, "Confirm and start")
    click(app, "Reject draft")
    assert len(app.selectbox) == 1


def test_statement_conflict(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_DIR", str(tmp_path))
    app = AppTest.from_file("../app.py", default_timeout=15).run()
    app.text_input(key="request").set_value(
        "Slack in India for founders, exclude Teams, last 30 days"
    ).run()
    click(app, "Propose new plan")
    app.radio(key="mode").set_value("Edit statement").run()
    app.text_area[0].set_value(app.text_area[0].value.replace("India", "Canada")).run()
    assert (
        app.warning
        and next(b for b in app.button if b.label == "Confirm and start").disabled
    )
    click(app, "Use statement changes")
    app.radio(key="mode").set_value("Use a form · Edit fields").run()
    assert app.text_input(key="field_geography").value == "Canada"
    assert app.text_input(key="field_exclusions").value == "Teams"
    app.text_area(key="private_notes").set_value("private memo").run()
    app.radio(key="field_display").set_value("Tables only").run()
    click(app, "Confirm and start")
    assert b"private memo" not in (tmp_path / "research.sqlite").read_bytes()
