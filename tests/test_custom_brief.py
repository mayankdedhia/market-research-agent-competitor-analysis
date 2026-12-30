import re
from io import BytesIO
from zipfile import ZipFile

import pytest

from market_research import Research
from market_research.reports.custom import ACTIONS
from market_research.reports.exports import manifest
from notebooks.custom_replay import replay_custom


@pytest.mark.parametrize("kind", ["Physical product", "SaaS subscription"])
def test_custom_brief_roundtrip(tmp_path, kind, monkeypatch):
    def unexpected(*args):
        pytest.fail("Custom review must not recollect")

    monkeypatch.setattr("market_research.service.collect", unexpected)
    selection, profiles = replay_custom(kind)
    target = selection.spec.target
    with Research(tmp_path) as service:
        key = service.enqueue_custom(selection, profiles)
        profiles.clear()
        assert service.execute(service.claim())
        draft = service.review(key)
        assert draft.target == target
        assert [r["name"] for r in draft.records] == [
            target,
            "Beacon",
            "Aster",
            "Delta",
        ]
        assert [v.kind for v in draft.views] == ["Price bars", "Feature matrix"]
        assert "Asana" not in draft.markdown and "Canvasport" not in draft.markdown
        assert "Delta · Recent news · Missing" in draft.markdown
        assert "https://guide.example/Beacon" in draft.markdown
        assert (
            "## Evidence" in draft.markdown
            and "https://target.example/pricing" in draft.markdown
        )
        assert set(re.findall(r"\[\[(\d+)\]\]", draft.markdown)) == set(
            re.findall(r"### Source (\d+)", draft.markdown)
        )
        if kind == "Physical product":
            assert (
                "INR 2000 per item" in draft.markdown and "Graphite" in draft.markdown
            )
            assert "monthly" not in draft.markdown.lower()
        else:
            assert "INR 200 per seat per month · annual billing" in draft.markdown
        old = service.preview(draft, ["HTML"])
        with pytest.raises(ValueError):
            service.download(key)
        service.respond(
            draft,
            "revise",
            draft.action,
            audience="Founder",
            stakeholders=[a for a in ACTIONS if a != "Founder"],
        )
    with Research(tmp_path) as service:
        assert service.execute(service.claim())
        revised = service.review(key)
        assert revised.version == 2 and revised.records == draft.records
        assert revised.action == ACTIONS["Founder"]
        assert all(a in revised.markdown for a in ACTIONS)
        with pytest.raises(ValueError):
            service.respond(revised, "approve", reviewed=manifest(old))
        files = service.preview(
            revised, ["HTML", "ZIP" if kind == "Physical product" else "Tables ZIP"]
        )
        assert b"plot-0" in files["brief.html"]
        assert b"https://target.example/pricing" in files["brief.html"]
        with ZipFile(BytesIO(files.get("brief.zip") or files["tables.zip"])) as archive:
            assert target in archive.read("brief.md").decode()
            if kind == "Physical product":
                assert archive.read("assets/chart-0.png").startswith(b"\x89PNG")
        service.respond(revised, "approve", reviewed=manifest(files))
        assert service.execute(service.claim())
    with Research(tmp_path) as service:
        assert service.approved(key) == revised
        assert all(service.download(key, n) == b for n, b in files.items())
        assert service.scope(key).target == target


def test_conflicts_and_rejection(tmp_path):
    selection, profiles = replay_custom("Physical product")
    for p in profiles.values():
        p["conflicts"]["Pricing"] = p["support"].pop("Pricing")
        p["status"]["Pricing"] = "Conflict"
    with Research(tmp_path) as service:
        key = service.enqueue_custom(
            selection, profiles, display="Choose charts", charts=["Price bars"]
        )
        service.execute(service.claim())
        draft = service.review(key)
        assert not draft.views
        assert "INR 2000" not in draft.markdown.partition("## Disputed entries")[0]
        assert "INR 2000" in draft.markdown.partition("## Disputed entries")[2]
        assert not any(r["offers"] for r in draft.records)
        service.preview(draft, ["HTML"])
        service.decide(draft, "reject")
        assert (
            not service.profiles(key) and not service.scope(key) and not service.saved()
        )
        with pytest.raises(ValueError):
            service.enqueue_custom(selection, {})


def test_custom_scope_safety(tmp_path):
    approved, profiles = replay_custom("SaaS subscription")
    with Research(tmp_path) as service:
        key = service.enqueue_custom(approved, profiles, display="Tables only")
        service.execute(service.claim())
        draft = service.review(key)
        assert not draft.views
        revised = service.decide(
            draft, "revise", "<script>alert(1)</script> ![bad](https://bad.example/img)"
        )
        html = service.preview(revised, ["HTML"])["brief.html"]
        assert b"<script>alert" not in html and b"<img" not in html


def test_custom_chart_eligibility(tmp_path):
    approved, profiles = replay_custom("SaaS subscription")
    for i, profile in enumerate(profiles.values()):
        offer = profile["support"]["Pricing"][0]["offers"][0]
        offer["plan"] = f"Unique tier {i}"
        if i < 2:
            news = profile["support"]["Recent news"]
            news.append(
                news[0]
                | {
                    "url": f"https://news.example/update-{i}",
                    "published": f"2026-12-{26 + i}",
                    "quote": profile["name"] + " released a new update.",
                }
            )
    with Research(tmp_path) as service:
        key = service.enqueue_custom(
            approved,
            profiles,
            display="Choose charts",
            charts=["Price bars", "Event timeline"],
        )
        service.execute(service.claim())
        draft = service.review(key)
        assert [v.kind for v in draft.views] == ["Event timeline"]
        assert "Price bars skipped" in draft.markdown
        assert "No matching price terms" in draft.markdown
        assert len(draft.views[0].values) == 5
        assert len(draft.views[0].figure().data[0].x) == 5


def test_feature_headers_keep_model_names_and_full_hover_labels():
    from market_research.reports.views import View

    names = (
        "Eylys Eye Massager",
        "AGARO Elite Eye Massager",
        "Enmode Eye Massager",
        "Caresmith Revive Eye Massager",
    )
    fig = View(
        kind="Feature matrix", caption="", labels=names, values=("heating",) * 4
    ).figure()
    assert fig.layout.xaxis.ticktext == (
        "Eylys",
        "AGARO Elite",
        "Enmode",
        "Caresmith Revive",
    )
    assert fig.data[0].x == names


@pytest.mark.parametrize("kind", ["Physical product", "SaaS subscription"])
def test_head_to_head_is_pair_specific_and_news_optional(kind):
    from market_research.reports.custom import custom_brief, snapshot
    from market_research.reports.exports import html_report

    approved, profiles = replay_custom(kind)
    for profile in profiles.values():
        profile["support"].pop("Recent news", None)
        profile["status"]["Recent news"] = "Missing"
    profiles["Beacon"]["support"]["Pricing"][0]["offers"][0]["currency"] = "USD"
    draft = custom_brief("demo", snapshot(approved, profiles), spec=approved.spec)
    body = draft.markdown.split("## Evidence")[0]
    assert "| Key differentiators | Limitations | Target audience |" in body
    assert "## Recent developments" not in body
    assert "Recent news" not in body
    assert body.count("**Verdict for ") == 3
    sections = body.split(f"### {approved.spec.target} vs ")
    assert len(sections) == 4
    assert "No clear winner" in sections[1] and "versus" not in sections[1]
    assert "Support in" in sections[2] and "is unconfirmed" in sections[2]
    assert "versus" in sections[2] and "lower quoted price" in sections[2]
    assert "Beacon" not in sections[2]
    assert html_report(draft).count(b"Verdict for ") == 3
