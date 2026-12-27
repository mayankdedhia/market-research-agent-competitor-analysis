from dataclasses import replace

import pytest

from market_research.discovery import discover
from market_research.discovery_sample import CASE, PROVIDERS, fixture_search, replay

EXPECTED = ("kiteframe.example", "loopnest.example", "proofharbor.example")


def test_clean_labels_and_duplicate_sources():
    result = replay()
    assert result.selected == EXPECTED
    assert not result.warnings
    assert len(result.ranked) == 4
    first = result.ranked[0]
    assert first.score == 10
    assert len(first.sources) == 2
    assert set(first.providers) == set(PROVIDERS)
    shuffled = replace(CASE, products=tuple(reversed(CASE.products)))
    assert (
        discover(
            shuffled, lambda provider, _: fixture_search()(provider, _)[::-1]
        ).ranked
        == result.ranked
    )


@pytest.mark.parametrize(
    "excluded", ["Kite Frame", "https://WWW.kiteframe.example/pricing", "KITEFRAME"]
)
def test_exclusion_removes_all_aliases(excluded):
    result = replay(exclusions=excluded)
    assert result.selected == (*EXPECTED[1:], "inkpad.example")


def test_boundary_tie_requires_explicit_review():
    result = replay(tie=True)
    assert not result.selected
    assert "tie" in result.review
    choice = (*EXPECTED[:2], "inkpad.example")
    assert result.choose(choice) == choice
    for invalid in [
        choice[:2],
        (*choice[:2], choice[0]),
        (*choice[:2], "canvasport.example"),
    ]:
        with pytest.raises(ValueError):
            result.choose(invalid)


def test_partial_coverage_and_shortfall():
    result = replay(("Tavily",))
    assert result.warnings and not result.selected
    assert len(result.ranked) == 2
    assert "three" in result.review
    degraded = replay(("Tavily", "Exa"))
    assert degraded.selected == EXPECTED and degraded.warnings
    with pytest.raises(ValueError, match="provider"):
        replay(())


def test_ambiguous_scope_stops_before_search():
    scope = replace(
        CASE, spec=CASE.spec.model_copy(update={"target": "Mercury", "website": ""})
    )

    def unexpected(*args):
        pytest.fail("search called before clarification")

    with pytest.raises(ValueError, match="Mercury"):
        discover(scope, unexpected)


def test_same_query_and_no_bonus_for_self_citation():
    from pydantic import HttpUrl

    from market_research.discovery import Hit

    queries = []

    def search(provider, query):
        queries.append((provider, query))
        return [
            Hit("kiteframe.example", HttpUrl("https://blog.kiteframe.example/news"))
        ]

    result = discover(CASE, search)
    assert [name for name, _ in queries] == list(PROVIDERS)
    assert len({q for _, q in queries}) == 1
    assert result.ranked[0].score == 9


def test_hits_without_verified_products_cannot_qualify():
    result = discover(CASE, lambda *_: [])
    assert not result.ranked and result.review and not result.warnings
