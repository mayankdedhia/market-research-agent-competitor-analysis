from streamlit.testing.v1 import AppTest


def click(app, label):
    next(b for b in app.button if b.label == label).click().run()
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
