import pytest

from market_research.discovery import discover
from market_research.discovery_sample import CASE, fixture_search
from market_research.providers import ADAPTERS


@pytest.mark.parametrize(
    "name,field,key",
    [
        ("Context", "description", "index"),
        ("Exa", "text", "numResults"),
        ("Tavily", "content", "max_results"),
    ],
)
def test_adapter(name, field, key):
    adapter = ADAPTERS[name]
    assert adapter.payload("test") == {
        "query": "test",
        key: {"id": "web"} if name == "Context" else 10,
    }
    row = {"url": "https://brand.example/product", field: "example", "title": "Brand"}
    pages = adapter.parse(
        {
            "results": [
                row,
                row,
                None,
                {"url": "file:///bad"},
                {"url": "https://user:pass@brand.example/"},
            ]
        }
    )
    assert (
        len(pages) == 1 and pages[0].excerpt == "example" and pages[0].title == "Brand"
    )
    assert not adapter.parse({"results": []})
    for broken in [{}, {"results": "error"}, {"results": [{}]}]:
        with pytest.raises(ConnectionError):
            adapter.parse(broken)


def test_replay_overlap():
    search = fixture_search()
    discover(CASE, search)
    a, b, c = search.measurements
    assert a.query == b.query == c.query
    assert a.domains & b.domains & c.domains == {"kiteframe.example"}
    assert len(a.pages) == 4
