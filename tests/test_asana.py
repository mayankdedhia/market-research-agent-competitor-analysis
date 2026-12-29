import pytest

from market_research.asana import SNAPSHOT, rank_asana


def test_review_tie_and_evidence():
    result = rank_asana(SNAPSHOT)
    assert [c.fit.name for c in result.ranked] == [
        "Jira",
        "ClickUp",
        "monday dev",
        "Trello",
    ]
    assert [c.score for c in result.ranked] == [8, 8, 7, 7]
    assert "tie" in result.review and not result.selected
    assert len(result.ranked[0].sources) == 2
    assert result.ranked[0].providers == ("Context", "Exa")
    assert result.choose(("clickup.com", "atlassian.com", "trello.com"))
    with pytest.raises(ValueError):
        result.choose(("clickup.com", "atlassian.com", "wrike.com"))


def test_no_backfill_or_unreviewed_product():
    result = rank_asana(
        {
            "Jira Software": ("Exa",),
            "Jira": ("Exa",),
            "Invented": ("Exa",),
            "Asana": ("Exa",),
        }
    )
    assert [c.fit.name for c in result.ranked] == ["Jira"]
    assert result.review and not result.selected
    assert not rank_asana({}).ranked
