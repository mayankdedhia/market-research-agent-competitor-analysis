import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from pydantic import ValidationError

from market_research.assistance import assist, intake_text
from market_research.intake import PlanDraft


def test_preview_required_and_edits_preserved():
    plan = PlanDraft.propose("Slack in India", instructions="private").edit(
        buyer="Designers"
    )
    preview = intake_text(plan)
    assert "private" not in preview and "Designers" not in preview
    model = FakeListChatModel(
        responses=[
            '{"market":"team collaboration","buyer":"developers","geography":"US"}'
        ]
    )
    with pytest.raises(ValueError, match="preview"):
        assist(plan, model, approved_text="")
    result = assist(plan, model, approved_text=preview)
    assert result.spec.buyer == "Designers" and result.spec.geography == "India"
    assert result.spec.market == "team collaboration"
    assert result.origin("market") == "Suggested"
    assert result.edit(days=20).spec.market == result.spec.market
    assert result.edit(target="Canvasport").spec.market == "project management"
    with pytest.raises(ValueError):
        result.confirm(plan.confirmation)


@pytest.mark.parametrize(
    "response", ['{"target":"Other"}', '{"spending_cap":20}', '{"market":"  "}']
)
def test_model_cannot_change_identity_or_budget(response):
    plan = PlanDraft.propose("Canvasport")
    with pytest.raises(ValidationError):
        assist(
            plan,
            FakeListChatModel(responses=[response]),
            approved_text=intake_text(plan),
        )


def test_scoped_discovery_tool():
    from unittest.mock import Mock

    from langchain_core.messages import AIMessage

    from market_research.assistance import discover_with_model
    from market_research.discovery_sample import CASE, fixture_search, replay

    model = Mock()
    search = fixture_search()
    call = {"name": "search_alternatives", "args": {"focus": "buyer"}, "id": "one"}
    for calls in [
        [],
        [call, call],
        [dict(call, name="write")],
        [dict(call, args={"focus": "buyer", "query": "other"})],
    ]:
        model.bind_tools.return_value.invoke.return_value = AIMessage(
            content="", tool_calls=calls
        )
        with pytest.raises(ValueError):
            discover_with_model(CASE, model, search)
        assert not search.measurements
    model.bind_tools.return_value.invoke.return_value = AIMessage(
        content="", tool_calls=[call]
    )
    assert discover_with_model(CASE, model, search) == replay()
    assert len(search.measurements) == 3
    assert all(r.query.startswith("For creative teams") for r in search.measurements)
