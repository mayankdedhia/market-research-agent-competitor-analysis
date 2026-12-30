"""Run from the project root with python -m notebooks.evaluate."""

import json
from time import perf_counter

from market_research.evaluation import check_export, precision_at_three, score_evidence

if __package__:
    from .custom_replay import discovery_review, replay_custom
else:
    from custom_replay import discovery_review, replay_custom

CASES = {"Physical product": "Eylys Eye Massager", "SaaS subscription": "Nimbus"}
ACCEPTABLE = {"Aster", "Beacon", "Cedar", "Delta"}


def references(kind):
    physical = kind == "Physical product"
    buyer = "travellers" if physical else "design studios"
    limitation = (
        "Charger sold separately." if physical else "Free plan limited to 5 users."
    )
    features = (
        ("adjustable heat", "adjustable heat", "wireless charging", "adjustable heat")
        if physical
        else ("custom reports", "custom reports", "task tracking", "custom reports")
    )
    amounts = (
        ("2000", "2100", "2200", "2300") if physical else ("200", "210", "220", "230")
    )
    labels = {}
    names = (CASES[kind], "Beacon", "Aster", "Delta")
    for i, name in enumerate(names):
        site = f"https://{('target', 'beacon', 'aster', 'delta')[i]}.example"
        source = {"url": site + "/features"}
        labels[name] = {
            "Pricing": {
                "url": site + "/pricing",
                "observed": "2026-12-30",
                "offers": [
                    {
                        "amount": amounts[i],
                        "currency": "INR",
                        "billing": "one-time" if physical else "annual",
                        "period": None if physical else "month",
                        "unit": "item" if physical else "seat",
                        "plan": name if physical else "Studio",
                        "variant": "Graphite" if physical else "Studio",
                    }
                ],
            },
            "Core features": source | {"quote": f"{name} includes {features[i]}."},
            "Positioning": source | {"quote": f"Designed for {buyer}."},
            "Limitations": source | {"quote": f"{name} · {limitation}"},
            "Recent news": None
            if name == "Delta"
            else {
                "url": f"https://news.example/{i}",
                "published": f"2026-12-{20 + i}",
                "quote": f"{name} announced a new product edition.",
            },
        }
    return labels


def evaluate(kind):
    start = perf_counter()
    labels = references(kind)
    result = {
        "case": kind,
        "precision_at_three": None,
        "supported": 0,
        "expected": sum(
            value is not None for fields in labels.values() for value in fields.values()
        ),
        "failures": [],
    }
    stage = "discovery"
    try:
        review = discovery_review(kind)
        ranked = [m.name for m in review.ranked]
        result["precision_at_three"] = precision_at_three(ranked, ACCEPTABLE)
        if result["precision_at_three"] < 0.85:
            result["failures"].append("discovery/precision")
        stage = "evidence"
        selection, profiles = replay_custom(kind, review=review)
        hits, _, errors = score_evidence(profiles, labels)
        result["supported"] = hits
        result["failures"].extend(errors)
        stage = "workflow"
        result["failures"].extend(check_export(selection, profiles, tuple(labels)))
    except Exception as exc:  # noqa: BLE001
        # Keep failed cases in the denominator without printing private exception text.
        result["failures"].append(f"{stage}/{type(exc).__name__}")
    result["elapsed_ms"] = round((perf_counter() - start) * 1000, 1)
    return result


def run():
    rows = [evaluate(kind) for kind in CASES]
    return {
        "dataset": "custom-replay-v1",
        "mode": "offline",
        "model": None,
        "prompt": None,
        "provider_cost_usd": 0,
        "passed": sum(not row["failures"] for row in rows),
        "total": len(rows),
        "cases": rows,
    }


if __name__ == "__main__":
    report = run()
    print(json.dumps(report, indent=2))
    raise SystemExit(int(report["passed"] != report["total"]))
