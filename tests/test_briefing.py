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
        old = len(calls) <= 4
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
        assert len(calls) == 8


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


def test_compact_profiles_and_full_evidence_comparisons():
    from market_research.reports import findings
    from market_research.reports.briefing import split_sources
    from market_research.reports.exports import html_report

    items = [
        {
            "url": "https://trello.com/features",
            "quote": "Boards, sprints, backlogs, forms, cards, dashboards, checklists",
        },
        {"url": "https://trello.com/guide", "quote": "Checklists"},
    ]
    draft = findings(
        "compact",
        {
            "trello.com": {
                "observed": "2026-12-29",
                "issues": ["Pricing needs review."],
                "evidence": {},
                "support": {"Core features": items},
            }
        },
    )
    main, sources = split_sources(draft.markdown)
    profile = main.split("## Trello\n")[1].split("## Suggested")[0]
    assert (
        "Pricing" not in profile
        and profile.count("- **") == 5
        and "- **Checklists** —" in profile
    )
    assert "dashboards" not in profile and items[0]["quote"] in sources
    assert "### Asana vs Trello" in main and "Not collected in this run" in main
    assert "**Pros for Trello**" in main and "**Cons for Trello**" in main
    assert "See comparison" not in main and "Documented by both" not in main
    html = html_report(draft).decode()
    assert "<details><summary>Sources</summary>" in html
    assert (
        html.index("<details>") < html.index('id="source-1"') < html.index("</details>")
    )


def test_sample_compares_only_selected_rivals_and_preserves_sources_in_zip():
    from market_research.reports.exports import archive

    draft = render(
        "demo",
        "Founder",
        1,
        "Trial",
        domains=("kiteframe.example", "loopnest.example", "inkpad.example"),
    )
    assert draft.markdown.count("### Canvasport vs ") == 3
    assert "| Canvasport | Entry · USD 12" in draft.markdown
    for kind in ("Feature matrix", "Price bars"):
        assert next(v for v in draft.views if v.kind == kind).labels[0] == "Canvasport"
    assert "### Canvasport vs Inkpad" in draft.markdown
    assert "Proofharbor" not in draft.markdown
    with ZipFile(BytesIO(archive(draft, tables=True))) as bundle:
        assert bundle.read("brief.md") == draft.markdown.encode()
        assert draft.markdown.endswith("</details>")


def test_feature_changes_compare_all_mentions_across_report_formats():
    from market_research.reports.briefing import changes

    row = render("demo", "Founder", 1, "Trial").records[0]
    old = {**row, "feature": "Older display order"}
    baseline = {"records": [old], "version": 1, "as_of": row["observed"], "days": 90}
    assert "Feature mentions differ" not in changes([row], baseline, 90)
    old["features"] = [*old["features"], "templates"]
    assert "Earlier only · templates" in changes([row], baseline, 90)


@pytest.mark.parametrize("manual", [True, False])
def test_timeline_threshold_across_products(manual):
    from market_research.asana import SCOPE
    from market_research.reports import findings
    from market_research.reports.exports import html_report

    spec = (
        SCOPE.model_copy(
            update={"display": "Choose charts", "charts": ("Event timeline",)}
        )
        if manual
        else SCOPE
    )

    def event(day):
        return {
            "published": f"2026-12-{day:02}",
            "quote": f"Released update {day}",
            "url": f"https://example.com/news/{day}",
        }

    profiles = {
        domain: {
            "observed": "2026-12-30",
            "evidence": {},
            "issues": [],
            "support": {"Recent news": [event(i)]},
        }
        for i, domain in enumerate(
            ("asana.com", "trello.com", "clickup.com", "atlassian.com"), 1
        )
    }
    news = profiles["trello.com"]["support"]["Recent news"]
    news.extend(
        [
            {**event(2), "url": "https://example.com/duplicate"},
            {**event(5), "published": "2025-12-01"},
        ]
    )
    four = findings("four", profiles, spec=spec)
    assert not four.views and "Released update 2" in four.markdown
    assert ("Event timeline skipped" in four.markdown) is manual
    assert b"plotly-graph-div" not in html_report(four)
    news.append(event(5))
    five = findings("five", profiles, spec=spec)
    (view,) = five.views
    assert view.kind == "Event timeline" and len(view.values) == 5
    assert view.labels.count("Trello") == 2
    assert view.values[-1] == "2026-12-05"
    assert "Released update 5" in five.records[0]["news"]
    assert "Released update 2" not in five.records[0]["news"]
    assert b'class="plotly-graph-div"' in html_report(five)
