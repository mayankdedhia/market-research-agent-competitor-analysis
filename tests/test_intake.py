import pytest

from market_research import Research
from market_research.intake import PlanDraft

REQUEST = "Slack in India for founders, exclude Teams, last 30 days"


def test_query_and_form():
    simple = PlanDraft.propose("Slack")
    assert simple.spec.market == "workplace messaging"
    assert simple.origin("target") == "Provided"
    assert simple.origin("market") == "Suggested"
    assert not simple.spec.website and not simple.spec.questions
    query = PlanDraft.propose(REQUEST)
    form = PlanDraft.propose(
        target="Slack",
        geography="India",
        exclusions="Teams",
        days=30,
    )
    assert query.confirm(query.confirmation) == form.confirm(form.confirmation)
    text = query.spec.statement.replace("India", "Canada")
    changes = query.statement_changes(text)
    assert changes == {"geography": "Canada"}
    assert query.origin("geography") == "Provided"
    updated = query.edit(**changes).edit(audience="Analyst")
    assert updated.origin("geography") == "Edited"
    assert updated.spec.days == 30 and updated.spec.exclusions == "Teams"
    assert (
        "Canada" in updated.spec.statement and "Analyst" not in updated.spec.statement
    )
    assert updated.spec.objective == simple.spec.objective
    assert "audience" not in query.provided
    with pytest.raises(ValueError):
        updated.confirm(query.confirmation)
    with pytest.raises(ValueError):
        query.statement_changes("Find four rivals instead.")


@pytest.mark.parametrize(
    "plan",
    [
        PlanDraft.propose(""),
        PlanDraft.propose("Mercury competitors"),
        PlanDraft.propose("Mercury", website="unresolved"),
        PlanDraft.propose(REQUEST, rivals="teams"),
        PlanDraft.propose("Slack", instructions="Compare five competitors"),
        PlanDraft.propose("Slack", display="Choose charts"),
    ],
)
def test_blocked_plans(tmp_path, plan):
    with Research(tmp_path) as service:
        assert plan.spec.questions
        with pytest.raises(ValueError):
            service.submit(plan, plan.confirmation)
        assert not service.pending()


@pytest.mark.parametrize(
    "display,charts",
    [
        ("Automatic", ()),
        ("Tables only", ()),
        ("Choose charts", ("Price bars", "Feature matrix")),
    ],
)
def test_confirmation_replay(tmp_path, display, charts):
    plan = PlanDraft.propose("Canvasport").edit(
        website="https://canvasport.example", display=display, charts=charts
    )
    with Research(tmp_path) as service:
        key = service.submit(plan, plan.confirmation)
    with Research(tmp_path) as service:
        assert service.submit(plan, plan.confirmation) == key
        assert service.pending() == [key]
        assert service.scope(key) == plan.spec
        assert "Canvasport" in service.review(key).markdown
        service.decide(service.review(key), "approve")
        assert service.submit(plan, plan.confirmation) == key
        assert service.scope(key).charts == charts
        assert not service.pending()


def test_discard_unapproved_scope(tmp_path, monkeypatch):
    with Research(tmp_path) as service:
        plan = PlanDraft.propose("Canvasport, exclude Teams, exclude Chat")
        assert plan.spec.exclusions == "Teams, Chat"
        key = service.submit(plan, plan.confirmation)
        service.decide(service.review(key), "reject")
        assert service.scope(key) is None
        later = plan.edit(days=15)
        key = service.submit(later, later.confirmation)
        monkeypatch.setattr("market_research.service.now", lambda: 4_000_000_000)
        assert service.scope(key) is None


def test_custom_product_cannot_run_sample(tmp_path):
    plan = PlanDraft.propose("Canvasport").edit(target="Eylys Eye Massager")
    with Research(tmp_path) as service:
        with pytest.raises(ValueError, match="only supports Canvasport"):
            service.submit(plan, plan.confirmation)
        assert not service.jobs()


@pytest.mark.parametrize(
    "instruction",
    ["Compare one competitor", "Find 2 rivals", "Include two competitors"],
)
def test_custom_shortlists_in_instructions(instruction):
    plan = PlanDraft.propose("Eylys Eye Massager", instructions=instruction)
    assert not plan.spec.questions
    assert "up to three competitors" in plan.spec.statement
    assert plan.statement_changes(plan.spec.statement) == {}
