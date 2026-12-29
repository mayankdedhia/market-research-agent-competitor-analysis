from concurrent.futures import ThreadPoolExecutor

import pytest

from market_research import Research
from market_research.intake import PlanDraft


def enqueue(desk, region):
    plan = PlanDraft.propose(target="Canvasport", geography=region)
    return desk.enqueue(plan, plan.confirmation)


def test_four_jobs_restart_and_decisions(tmp_path):
    with Research(tmp_path) as desk:
        a, b, c, d = [
            enqueue(desk, region) for region in ("US", "UK", "India", "Japan")
        ]
        first, second, third = [desk.claim() for _ in range(3)]
        assert [first.key, second.key, third.key] == [a, b, c]
        assert desk.claim() is None
        desk.execute(first)
        fourth = desk.claim()
        assert fourth.key == d
        original = desk.review(a)
        desk.respond(original, "revise", "US only")
        with pytest.raises(ValueError):
            desk.respond(original, "approve")
        desk.cancel(b)
        assert not desk.execute(second)
        desk.execute(third)
        desk.execute(fourth)
    with Research(tmp_path) as desk:
        resume = desk.claim()
        assert resume.key == a
        desk.execute(resume)
        updated = desk.review(a)
        assert updated.version == 2 and updated.action == "US only"
        with pytest.raises(ValueError):
            desk.respond(original, "approve")
        desk.decide(updated, "approve")
        assert desk.saved() == [a]
        assert desk.scope(a).geography == "US"
        assert desk.scope(b) is None
        for key, region in [(c, "India"), (d, "Japan")]:
            assert desk.scope(key).geography == region
            assert "US only" not in desk.review(key).markdown
            with pytest.raises(ValueError):
                desk.download(key)


def test_atomic_claims_and_recovery(tmp_path, monkeypatch):
    with Research(tmp_path) as desk:
        ids = [enqueue(desk, str(i)) for i in range(4)]

    def claim(_):
        with Research(tmp_path) as worker:
            return worker.claim()

    with ThreadPoolExecutor(max_workers=5) as pool:
        leases = [x for x in pool.map(claim, range(5)) if x]
    assert {x.key for x in leases} == set(ids[:3])
    with Research(tmp_path) as desk:
        stamp = max(x.until for x in leases) + 1
        monkeypatch.setattr("market_research.service.now", lambda: stamp)
        fresh = desk.claim()
        assert fresh.key == ids[0]
        assert not desk.execute(next(x for x in leases if x.key == fresh.key))
        assert desk.execute(fresh)
        assert desk.pending() == [fresh.key]


def test_cancel_queued_and_duplicate(tmp_path):
    with Research(tmp_path, slots=1) as desk:
        enqueue(desk, "US")
        plan = PlanDraft.propose("Canvasport")
        key = desk.enqueue(plan, plan.confirmation)
        running = desk.claim()
        assert desk.claim() is None
        desk.cancel(key)
        assert desk.enqueue(plan, plan.confirmation) == key
        desk.execute(running)
        assert desk.claim() is None
        assert desk.scope(key) is None


def test_failed_approval_rolls_back_and_retries(tmp_path, monkeypatch):
    with Research(tmp_path) as desk:
        draft = desk.start("Executive", consent=True)
        desk.respond(draft, "approve")
        desk.respond(draft, "approve")
        original = desk._transition

        def fail_after_write(key, response):
            original(key, response)
            raise RuntimeError("simulated interruption")

        with monkeypatch.context() as patch:
            patch.setattr(desk, "_transition", fail_after_write)
            with pytest.raises(RuntimeError):
                desk.execute(desk.claim())
        assert desk.saved() == []
        assert desk.jobs()[0]["status"] == "failed"
    with Research(tmp_path) as desk:
        desk.retry(draft.run_id)
        assert desk.execute(desk.claim())
        assert desk.download(draft.run_id) == draft.markdown.encode()


def test_legacy_checkpoint(tmp_path):
    with Research(tmp_path) as desk:
        draft = desk.start("Founder", consent=True)
        with desk.db:
            desk.db.execute("INSERT INTO runs SELECT id,expires FROM jobs")
            desk.db.execute("DELETE FROM jobs")
    with Research(tmp_path) as desk:
        assert desk.review(draft.run_id) == draft
        desk.decide(draft, "approve")
        assert desk.saved() == [draft.run_id]
