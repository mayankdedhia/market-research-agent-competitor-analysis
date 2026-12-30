import json
import socket

import pytest

from notebooks import benchmark


def test_offline_sdk_no_network(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Local benchmark attempted a network connection")

    monkeypatch.setattr(socket.socket, "connect", unexpected)
    monkeypatch.setattr(benchmark, "dotenv_values", unexpected)
    report = benchmark.run()
    assert not report["upload"]
    assert report["passed"] == report["total"] == 6
    assert {row["case"] for row in report["cases"]} == set(benchmark.EXPECTED)
    assert all(row["provider_calls"] == row["cost_usd"] == 0 for row in report["cases"])
    assert all(
        term not in json.dumps(report)
        for term in ("https://", "Beacon", "Eylys", "Nimbus", "/Users/")
    )


def test_reject_unexpected_hosted_case():
    class Changed:
        def has_dataset(self, **kwargs):
            return True

        def list_examples(self, **kwargs):
            return benchmark.examples()[:-1]

    with pytest.raises(ValueError, match="fixture mismatch"):
        benchmark.hosted_data(Changed(), benchmark.examples())


def test_metric_requires_both_counts_and_failures():
    reference = {"supported": 19, "failures": ["gap"]}
    assert not benchmark.matches_reference({"supported": 19, "failures": []}, reference)
    assert not benchmark.matches_reference(
        {"supported": 18, "failures": ["gap"]}, reference
    )
