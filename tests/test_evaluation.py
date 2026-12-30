import pytest

from market_research.evaluation import precision_at_three, score_evidence
from notebooks import evaluate


def test_distinct_first_three_only():
    acceptable = {"A", "B", "C"}
    assert precision_at_three(["A", "A", "X", "B"], acceptable) == 1 / 3
    assert precision_at_three(["B"], acceptable) == 1 / 3
    with pytest.raises(ValueError):
        precision_at_three([], {"A"})


@pytest.mark.parametrize("kind", evaluate.CASES)
def test_replay(kind):
    result = evaluate.evaluate(kind)
    assert not result["failures"], result
    assert result["supported"] == result["expected"] == 19
    assert result["precision_at_three"] == 1


def test_evidence_corruption():
    kind = "SaaS subscription"
    _, profiles = evaluate.replay_custom(kind)
    support = profiles["Beacon"]["support"]
    support["Pricing"][0]["offers"][0]["billing"] = "monthly"
    support["Core features"][0]["url"] = support["Pricing"][0]["url"]
    support["Positioning"].append({"quote": "Unsupported"})
    support["Limitations"].clear()
    profiles["Delta"]["support"]["Recent news"] = support["Recent news"]
    hits, total, failures = score_evidence(profiles, evaluate.references(kind))
    assert (hits, total) == (16, 19)
    assert failures == [
        "gap/Delta/Recent news",
        "miss/Beacon/Core features",
        "miss/Beacon/Limitations",
        "miss/Beacon/Pricing",
        "unsupported/Beacon/Core features",
        "unsupported/Beacon/Positioning",
        "unsupported/Beacon/Pricing",
    ]


def test_failure_retained_without_exception_text(monkeypatch):
    def fail(kind):
        raise RuntimeError("private")

    monkeypatch.setattr(evaluate, "discovery_review", fail)
    report = evaluate.run()
    assert report["passed"] == 0 and report["total"] == 2
    for case in report["cases"]:
        assert case["expected"] == 19
        assert case["failures"] == ["discovery/RuntimeError"]
