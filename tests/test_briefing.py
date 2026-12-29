from io import BytesIO
from zipfile import ZipFile

import pytest

from market_research import Research
from market_research.intake import PlanDraft
from market_research.reports import ACTIONS, QUESTIONS, render
from market_research.reports.exports import manifest
from market_research.reports.views import select_views


def test_readers_and_baseline(tmp_path):
    with Research(tmp_path) as desk:
        original = desk.start("Analyst", consent=True)
        assert "First baseline" in original.markdown
        desk.decide(original, "approve")
        plan = PlanDraft.propose(
            "Canvasport",
            baseline=original.run_id,
            display="Tables only",
            audience="Analyst",
        )
        key = desk.submit(plan, plan.confirmation)
        draft = desk.review(key)
        assert not draft.views and draft.markdown.count("Same observation date") == 3
        desk.respond(
            draft,
            "revise",
            draft.action,
            domains=(*draft.domains[:2], "inkpad.example"),
            audience="Founder",
            stakeholders=tuple(a for a in ACTIONS if a != "Founder"),
        )
        desk.execute(desk.claim())
        revised = desk.review(key)
        assert all(q in revised.markdown for q in QUESTIONS.values())
        assert (
            revised.markdown.count("## Evidence") == 1
            and "outside the prior shortlist" in revised.markdown
        )
        assert revised.action == ACTIONS["Founder"] and revised.version == 2
        with pytest.raises(ValueError):
            desk.confirm_shortlist([], baseline=original.run_id)


def test_approval_binds_bytes(tmp_path):
    with Research(tmp_path) as desk:
        draft = desk.start("Founder", consent=True)
        first = desk.preview(draft, ["HTML"])
        with pytest.raises(ValueError):
            desk.download(draft.run_id, "brief.html")
        revised = desk.decide(
            draft,
            "revise",
            "<script>alert(1)</script> ![photo](https://example.org/pixel)",
        )
        with pytest.raises(ValueError):
            desk.respond(revised, "approve", reviewed=manifest(first))
        files = desk.preview(revised, ["HTML", "Tables ZIP"])
        assert b"<script>alert" not in files["brief.html"]
        assert b'<img src="https://example.org' not in files["brief.html"]
        with ZipFile(BytesIO(files["tables.zip"])) as archive:
            assert archive.namelist() == ["brief.md"]
        desk.respond(revised, "approve", reviewed=manifest(files))
    with Research(tmp_path) as desk:
        desk.execute(desk.claim())
        desk.respond(revised, "approve", reviewed=manifest(files))
        for name, data in files.items():
            assert desk.download(draft.run_id, name) == data
        desk.db.execute("UPDATE artifacts SET body=x'00'")
        with pytest.raises(ValueError):
            desk.download(draft.run_id, "brief.html")


def test_static_failure_requires_separate_preview(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("Chrome unavailable")

    monkeypatch.setattr("plotly.io.write_images", fail)
    with Research(tmp_path) as desk:
        draft = desk.start("Founder", consent=True)
        with pytest.raises(RuntimeError):
            desk.preview(draft, ["ZIP"])
        assert desk.review(draft.run_id) == draft and not desk.saved()
        assert "tables.zip" in desk.preview(draft, ["Tables ZIP"])


def test_unsupported_and_incompatible():
    spec = PlanDraft.propose(
        "Canvasport",
        days=1,
        display="Choose charts",
        charts=("Price bars", "Event timeline", "Radar chart"),
    ).spec
    draft = render("key", spec.audience, 1, "Test", spec=spec)
    assert len(draft.views) == 1
    assert (
        "Radar chart skipped" in draft.markdown
        and "Event timeline skipped" in draft.markdown
    )
    a, b, c = draft.records
    b["offers"][0]["billing"] = "monthly"
    c["offers"][0]["unit"] = "team"
    assert not select_views(spec, [a, b, c])[0]


def test_public_baseline_remaps_citations_and_reuses_evidence(tmp_path, monkeypatch):
    calls = []

    def collect(domain, update):
        calls.append(domain)
        old = len(calls) <= 3
        page = "original" if old else "current"
        return {
            "observed": "2026-12-01" if old else "2026-12-15",
            "issues": [],
            "evidence": {
                "Core features": {
                    "url": f"https://{domain}/{page}",
                    "quote": "Boards" if old else "Templates",
                }
            },
        }

    monkeypatch.setattr("market_research.service.collect", collect)
    domains = ("trello.com", "clickup.com", "atlassian.com")
    with Research(tmp_path) as desk:
        first = desk.confirm_shortlist(domains)
        desk.execute(desk.claim())
        desk.decide(desk.review(first), "approve")
        second = desk.confirm_shortlist(
            domains[::-1], baseline=first, audience="Analyst"
        )
        desk.execute(desk.claim())
        draft = desk.review(second)
        assert draft.markdown.count("Feature mentions differ") == 3
        for domain in domains:
            assert f"https://{domain}/original" in draft.markdown
            assert f"https://{domain}/current" in draft.markdown
        desk.respond(draft, "revise", draft.action, audience="Consultant")
        desk.execute(desk.claim())
        assert desk.review(second).records == draft.records
        assert len(calls) == 6


def test_superscript_citations_keep_links_and_compare_with_older_reports():
    from market_research.reports.briefing import field_text
    from market_research.reports.public import Bibliography

    bib = Bibliography()
    for n in range(1, 13):
        item = {"url": f"https://example.com/page/{n}"}
        ref = bib.cite(item, "2026-12-30")
    assert ref == '[[12]](https://example.com/page/12 "Source 12")'
    assert bib.cite(item, "2026-12-30") == ref
    for links in (
        ref,
        "[¹²](https://example.com/page/12)",
        "[Source 12](https://example.com/page/12)",
        "[1](#source-1)",
    ):
        assert field_text({"feature": f"Boards {links}"}, "feature") == "Boards"
    draft = render("demo", "Founder", 1, ACTIONS["Founder"])
    assert "[[1]](#source-1)" in draft.markdown
