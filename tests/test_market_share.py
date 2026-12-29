import pytest

from market_research.asana import SCOPE
from market_research.evidence import audience_segments, semantic_gap
from market_research.market_share import URL, parse_share
from market_research.reports import findings
from market_research.reports.exports import html_report

PAGE = """<h1>Project Collaboration</h1><p>5 Technologies Tracked 1,000 Companies Tracked</p>
<table><tr><th>Ranking</th><th>Technology</th><th>Customers</th><th>Market share(Est.)(%)</th></tr>
<tr><td>1</td><td>Other vendor</td><td>700</td><td>70</td></tr>
<tr><td>2</td><td>JIRA Software</td><td>120</td><td>12</td></tr>
<tr><td>3</td><td>Asana</td><td>100</td><td>10</td></tr>
<tr><td>4</td><td>Trello</td><td>60</td><td>6</td></tr>
<tr><td>5</td><td>ClickUp</td><td>20</td><td>2</td></tr></table>"""


def test_share_uses_category_total_and_survives_text_exports():
    profiles = {
        d: {"observed": "2026-12-30", "issues": [], "evidence": {}}
        for d in ("asana.com", "trello.com", "clickup.com", "atlassian.com")
    }
    profiles["asana.com"]["market_share"] = parse_share(PAGE, "2026-12-30")
    profiles["clickup.com"]["evidence"]["Target audience"] = {
        "quote": "Built for engineering teams and project managers.",
        "url": "https://clickup.com/product",
    }
    draft = findings("share", profiles)
    (pie,) = draft.views
    assert pie.kind == "Market share" and pie.figure().data[0].type == "pie"
    assert pie.values == ("100", "60", "20", "120", "700")
    assert pie.labels[-1] == "Other tools · 70.00%"
    assert URL in pie.caption and "Worldwide" in pie.caption
    assert (
        "**Target audience** · engineering teams · project managers" in draft.markdown
    )
    assert b"Other tools" in html_report(draft)
    tables = findings(
        "tables", profiles, spec=SCOPE.model_copy(update={"display": "Tables only"})
    )
    assert not tables.views and "Asana · 10.00%" in tables.markdown
    profiles["monday.com"] = profiles.pop("trello.com")
    partial = findings("missing", profiles)
    assert not partial.views and "**Market share** · Unavailable" in partial.markdown


@pytest.mark.parametrize(
    "before,after",
    [
        ("1,000", "1,001"),
        ("<td>12</td>", "<td>29</td>"),
        ("Asana", "Trello"),
        ("Project Collaboration", "Other category"),
        ("5 Technologies", "6 Technologies"),
    ],
)
def test_inconsistent_share_snapshot_is_rejected(before, after):
    with pytest.raises(ValueError):
        parse_share(PAGE.replace(before, after), "2026-12-30")


def test_target_audience_requires_specific_segments():
    assert audience_segments("Built for software teams and agencies.") == [
        "software teams",
        "agencies",
    ]
    assert semantic_gap("Target audience", "Designed for teams")
    assert semantic_gap("Target audience", "Not intended for marketing teams")
