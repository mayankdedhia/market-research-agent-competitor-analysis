"""LangSmith evaluation of fixed synthetic cases. Upload only with --upload."""

import argparse
import json
import os
import subprocess
from contextlib import closing
from time import perf_counter
from uuid import uuid4

from dotenv import dotenv_values
from langsmith import Client, tracing_context
from langsmith.schemas import Example

from market_research.evaluation import score_evidence
from market_research.live import ROOT
from notebooks.evaluate import evaluate, references, replay_custom

DATASET = "week3-synthetic-v1"
# Each reference includes the expected number of supported facts and failure types.
EXPECTED = {
    "physical": (19, []),
    "subscription": (19, []),
    "wrong_billing": (18, ["miss", "unsupported"]),
    "wrong_source": (18, ["miss", "unsupported"]),
    "invented_news": (19, ["gap"]),
    "missing_limit": (18, ["miss"]),
}


def examples():
    return [
        Example(
            id=uuid4(),
            inputs={"case": case},
            outputs={"supported": hits, "failures": errors},
        )
        for case, (hits, errors) in EXPECTED.items()
    ]


def target(inputs):
    case = inputs["case"]
    if case not in EXPECTED:
        raise ValueError("Unknown synthetic case")
    kind = "Physical product" if case == "physical" else "SaaS subscription"
    start = perf_counter()
    # Keep all nested research operations local even in the hosted experiment.
    with tracing_context(enabled=False):
        if case in ("physical", "subscription"):
            row = evaluate(kind)
            hits, errors = row["supported"], row["failures"]
        else:
            _, profiles = replay_custom(kind)
            support = profiles["Beacon"]["support"]
            if case == "wrong_billing":
                support["Pricing"][0]["offers"][0]["billing"] = "monthly"
            elif case == "wrong_source":
                support["Core features"][0]["url"] = support["Pricing"][0]["url"]
            elif case == "invented_news":
                profiles["Delta"]["support"]["Recent news"] = support["Recent news"]
            elif case == "missing_limit":
                support["Limitations"].clear()
            hits, _, errors = score_evidence(profiles, references(kind))
    return {
        "supported": hits,
        "failures": sorted(e.split("/")[0] for e in errors),
        "elapsed_ms": round((perf_counter() - start) * 1000, 2),
        "provider_calls": 0,
        "cost_usd": 0,
    }


def matches_reference(outputs, reference_outputs):
    return all(outputs[k] == reference_outputs[k] for k in ("supported", "failures"))


def hosted_data(client, fixtures):
    if not client.has_dataset(dataset_name=DATASET):
        dataset = client.create_dataset(
            DATASET,
            description="Synthetic cases only. Two workflow checks and four evidence controls.",
        )
        client.create_examples(
            dataset_id=dataset.id,
            examples=[{"inputs": e.inputs, "outputs": e.outputs} for e in fixtures],
        )
    saved = list(client.list_examples(dataset_name=DATASET))

    def signature(rows):
        return sorted(json.dumps([e.inputs, e.outputs], sort_keys=True) for e in rows)

    if signature(saved) != signature(fixtures):
        raise ValueError("Hosted fixture mismatch. No evaluation started.")
    return saved


def run(upload=False):
    data = examples()
    options = {}
    if upload:
        env = dotenv_values(ROOT / ".env", interpolate=False) | dict(os.environ)
        if not env.get("LANGSMITH_API_KEY"):
            raise ValueError("Set LANGSMITH_API_KEY locally before uploading.")
        options = {
            "api_key": env["LANGSMITH_API_KEY"],
            "api_url": env.get("LANGSMITH_ENDPOINT") or None,
            "workspace_id": env.get("LANGSMITH_WORKSPACE_ID") or None,
        }
    revision = subprocess.check_output(
        ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True
    ).strip()
    metadata = {
        "dataset": DATASET,
        "revision": revision,
        "provider_mode": "fixture",
        "prompt": "none",
        "model": "none",
    }
    with closing(
        Client(**options, omit_traced_runtime_info=True, auto_batch_tracing=False)
    ) as client:
        if upload:
            data = hosted_data(client, data)
        results = client.evaluate(
            target,
            data=data,
            evaluators=[matches_reference],
            metadata=metadata,
            experiment_prefix=DATASET,
            upload_runs=upload,
            disable_evaluator_tracing=True,
            max_concurrency=0,
        )
        rows = []
        for item in results:
            run = item["run"]
            scores = item["evaluation_results"]["results"]
            rows.append(
                {
                    "case": item["example"].inputs["case"],
                    **(run.outputs or {}),
                    "passed": bool(
                        not run.error and len(scores) == 1 and scores[0].score == 1
                    ),
                }
            )
        return {
            **metadata,
            "upload": upload,
            "experiment": results.experiment_name,
            "passed": sum(r["passed"] for r in rows),
            "total": len(data),
            "cases": rows,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--upload",
        action="store_true",
        help="Send fixed synthetic inputs, scores and timing to LangSmith.",
    )
    report = run(parser.parse_args().upload)
    print(json.dumps(report, indent=2))
    raise SystemExit(int(report["passed"] != report["total"]))
