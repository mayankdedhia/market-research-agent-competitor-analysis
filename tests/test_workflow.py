import pytest

from market_research import Research


def test_restart_edit_approve_replay(tmp_path):
    with Research(tmp_path) as service:
        draft = service.start("Founder", consent=True)
        assert service.saved() == []
        assert "Synthetic" in draft.markdown
        for i in range(1, 4):
            assert f"(#source-{i})" in draft.markdown
            assert f"### Source {i}" in draft.markdown
    with Research(tmp_path) as service:
        assert service.review(draft.run_id) == draft
        revised = service.decide(draft, "revise", "Interview five design teams.")
        assert revised.version == 2 and revised.digest != draft.digest
        with pytest.raises(ValueError):
            service.decide(draft, "approve")
        assert not service.saved()
        service.decide(revised, "approve")
        service.decide(revised, "approve")
        assert service.saved() == [revised.run_id]
        assert service.download(revised.run_id) == revised.markdown.encode()


def test_consent_and_rejection(tmp_path):
    with Research(tmp_path) as service:
        with pytest.raises(ValueError):
            service.start("Analyst", consent=False)
        first = service.start("Analyst", consent=True)
        second = service.start("Consultant", consent=True)
        service.decide(first, "reject")
        assert service.pending() == [second.run_id]
        assert not service.saved()
        with pytest.raises(ValueError):
            service.decide(first, "approve")
        with pytest.raises(ValueError):
            service.download(second.run_id)


def test_expiry(tmp_path, monkeypatch):
    with Research(tmp_path) as service:
        first = service.start("Executive", consent=True)
        second = service.start("Executive", consent=True)
        service.decide(second, "approve")
        monkeypatch.setattr("market_research.service.now", lambda: 4_000_000_000)
        assert service.pending() == []
        with pytest.raises(ValueError):
            service.decide(first, "approve")
        assert service.download(second.run_id) == second.markdown.encode()
