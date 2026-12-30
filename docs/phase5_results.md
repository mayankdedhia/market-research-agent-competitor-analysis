# Phase 5 evaluation results

**30 December 2026 · Release target unverified.** The two live cases have **0 confirmed end-to-end passes**. Eylys lacks audience evidence. Zoom has a corrected preview awaiting human review and approval. No one has started the separate ten-person pilot. The [release rule](release.md#end-to-end-acceptance) requires at least eight passes, each under 900 seconds, and zero unauthorized writes.

The automated results below use [revision 6a369ac](https://github.com/mayankdedhia/market-research-agent-competitor-analysis/commit/6a369ac). Earlier live runs and later evidence corrections are shown separately.

## What passed

| Check | Result | Elapsed time | Provider cost |
| --- | --- | --- | --- |
| Combined pytest suite including notebooks and Chromium | 258/258 passed, 0 failed, 0 skipped | 75.65 s | USD 0 |
| Physical and subscription workflows | 2/2 passed, 38/38 expected facts matched, 2/2 intentional gaps preserved | 14.30 and 17.00 ms in a separate replay | USD 0 |
| Local LangSmith SDK | 6/6 distinct cases passed on every repetition, 60/60 executions | Per-case times below | USD 0 |
| Hosted LangSmith experiment | Blocked before upload. US dataset access returned HTTP 403 | No hosted measurement | No experiment created |

Two LangSmith SDK warnings concerned a deprecated Python API and the beta upload switch. Ruff passed. The combined suite includes the workflow and benchmark tests. Adding the rows would double-count checks. No prompt or model ran during offline evaluation.

### Local timing and failure detection

[Download all 60 observations](results/2026-12-30-local.csv). The benchmark ran alongside pytest. The same process ran the six cases in order ten times. Times measure each target function, including setup inside that function. They exclude SDK orchestration and human review. These are repeated measurements of six fixed cases.

| Synthetic case | Passed | Median ms | Min–max ms | What the scorer observed |
| --- | ---: | ---: | ---: | --- |
| Physical workflow | 10/10 | 16.595 | 15.56–51.52 | 19/19 facts and a preserved news gap |
| Subscription workflow | 10/10 | 14.995 | 14.21–16.87 | 19/19 facts and a preserved news gap |
| Wrong billing | 10/10 | 2.290 | 2.20–2.53 | 18/19, expected commitment missing and replacement unsupported |
| Wrong citation | 10/10 | 2.095 | 1.99–2.15 | 18/19, expected source missing and replacement unsupported |
| Invented news | 10/10 | 2.090 | 1.98–2.86 | 19/19, extra claim in a required gap |
| Removed limitation | 10/10 | 2.155 | 2.06–2.41 | 18/19, omission detected |

For each negative control, a pass requires the correct fact count and exact failure categories. All 40 injected errors were detected. The invented-news case shows why full recall alone cannot establish factual support.

## Live evidence and failures

Each field counts products with supporting evidence out of four, including the target. The three Zoom rows track **one case** through two live attempts and local corrections. The [source audit](live_validation.md) records the vendor links and selection changes.

| Observation | Pricing | Features | Audience | News | Outcome |
| --- | ---: | ---: | ---: | ---: | --- |
| Eylys India, approved Markdown | 4/4 | 4/4 | 0/4 | 0/4 | Partial. Three missing and one skipped for both audience and news. All 26 feature excerpts matched. |
| Zoom, first attempt | 0/4 | 1/4 | 0/4 | 1/4 | Failed. A Microsoft 365 restriction was wrongly attributed to Teams. |
| Zoom, second attempt after evidence review | 1/4 | 4/4 | 3/4 | 1/4 | Partial. Removed two locale mismatches and one rollout notice that failed to identify a change. |
| Zoom, corrected local preview | 4/4 | 4/4 | 4/4 | 1/4 | Pending approval. Three news gaps remain. No completed export trial. |

**Corrections.** Plan-specific extraction removed the unrelated Teams limit. A currency selector, a host-based rate and two-page bundle verification resolved the remaining three prices. An official small-business guide supplied the missing Meet audience. The operator changed source pages and reused same-day evidence. The final preview does not establish that a fresh unattended run will reproduce these results. Missing news is permitted when disclosed.

### Live latency and cost

| Zoom attempt | Discovery | Collection | Sum of timed stages | Searches | GPT-4.1 Mini calls | OpenRouter charge |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First | 22.59 s | 5.79 s | 28.38 s | 11 | 7 | $0.0063704 |
| Second | 22.06 s | 3.15 s | 25.21 s | 11 | 7 | $0.0044728 |
| Total | 44.65 s | 8.94 s | 53.59 s | 22 | 14 | $0.0108432 |

The ledger recorded costs for all 14 calls. The two attempts reserved $0.14 of budget. Only the reported charges appear in the table. Search credit costs are unknown. Later local corrections used no additional model calls or paid searches. Eylys timing and spend could not be isolated from earlier work.

The stage sums exclude queueing, human decisions, browser capture, verification, corrections, approval and opening a downloaded file. **End-to-end latency and total cost per completed brief are unknown.** There is no timed manual baseline or measured time saving.

## Targets still open

| [Engineering or pilot target](evaluation_strategy.md#agent-checks) | Evidence and remaining gap |
| --- | --- |
| Orchestrator ≥95% valid routes, zero unauthorized writes | Both synthetic approval checks passed with no unauthorized saves observed. No representative route audit or deployment-wide write count. Any unauthorized write blocks release. |
| Discovery ≥85% precision at three | 3/3 in each synthetic case. All four fictional candidates qualify. Independent live relevance labels are missing. |
| Collector ≥90% recall | No labeled inventory of available evidence. Product coverage above cannot establish retrieval recall. |
| Analyst ≥90% supported facts | 38/38 on the two known fixtures. No independent held-out fact set or model comparison. |
| Hosted evaluation | Dataset access denied. No hosted experiment, prompt comparison or model-quality score. |
| Pilot ≥8/10 shareable approved reports in under 900 seconds | 0 of 10 trials started. Pass rate undefined. No pilot reviewer checks, shareability responses, correction logs or abandonment data. |

Two users are planned for each audience. Executives, analysts, founders, consultants and social media agencies each have **0/2 trials started**. Both live checks used the Executive setting. Neither counts as a participant. The next release decision needs independent evidence review, authorized hosted access and the timed pilot, including partial, failed and abandoned trials.

## Reproduce the local checks

From the week3 checkout with Chromium installed, run the following commands. The benchmark uses the local SDK by default. See the [evaluation procedure](evaluation_strategy.md#langsmith-benchmark) for the optional hosted path.

```sh
uv run --locked --group visual --group notebooks pytest -q tests/test*.py tests/visual/browser_checks.py
uv run --locked --group visual --group notebooks python -m notebooks.evaluate
uv run --locked --group visual --group notebooks python -c 'from notebooks.benchmark import run; import json; print(json.dumps([run() for _ in range(10)]))'
```
