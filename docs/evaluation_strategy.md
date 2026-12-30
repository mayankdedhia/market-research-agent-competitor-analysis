# Evaluation strategy

[Phase 5 results · 30 December 2026](phase5_results.md) — 258 tests passed. Both live cases remain open and the timed pilot has not started.

Measure the complete workflow using the [release pilot](release.md#end-to-end-acceptance). A user must approve, download and open a shareable three-rival report in under 15 minutes. The target is at least eight passes across ten trials. Agent metrics diagnose failures. The human pilot remains open.

## Evaluation architecture

Three checks answer different questions. The offline checks test known inputs, live audits check actual vendor evidence, and the timed pilot measures whether users can finish the task.

```mermaid
flowchart TB
  F["Synthetic products and expected facts"] --> R["Replay physical and SaaS workflows"]
  F --> N["Inject four evidence errors"]
  R --> S["Score facts, gaps and approval checks"]
  S --> B["Local LangSmith SDK · six cases"]
  N --> B
  B -->|Optional authorized upload| H["Hosted experiment · access blocked"]
  B --> O["Offline results"]
  L["Eylys and Zoom Workplace"] --> V["Audit sources, plans and approvals"]
  T["Planned ten-person pilot"] --> U["Time review, export and opening"]
  O --> A["Phase 5 evidence"]
  V --> A
  U -.-> A
  A --> G["Release target still unverified"]
```

The [offline runner](../notebooks/evaluate.py) checks two workflows. The [benchmark](../notebooks/benchmark.py) reuses them and adds four negative controls. A passing control means the scorer detected the intended error. The local SDK can run without hosted access. The hosted attempt stopped before upload.

The [Phase 5 results](phase5_results.md) separate automated checks from the [live source audit](live_validation.md). A corrected preview still requires human approval. The pilot has not started. Its release threshold is at least eight of ten shareable briefs completed in under 15 minutes each, with zero unauthorized writes.

## Offline baseline

Run `uv run --locked --group visual --group notebooks python -m notebooks.evaluate` from the project root. The command prints JSON and exits with a nonzero status if either case fails. [Notebook 08](../notebooks/08_agent_evaluations.ipynb) adds a deliberately incorrect billing commitment.

The custom-replay-v1 dataset reuses [Notebook 09 fixtures](../notebooks/custom_replay.py) with [separate expected values](../notebooks/evaluate.py). These are hand-authored teaching examples dated 2026-12-30 with reserved domains, invented offers and no provider responses or user data. Eylys is a query label only. All four fictional candidates qualify, so precision at three checks distinct eligible names before the simulated reviewer replaces Cedar with Delta. Independent relevance labels are still needed.

Each case checks 19 source-linked facts for the target and three rivals, plus a required missing news field for Delta. Pricing checks compare normalized offer terms and observation date. Other facts require matching text and source URLs, plus publication dates for news. Unsupported extras fail even at full recall. The workflow checks the edited lineup, blocks downloads and saved reports before approval, then reopens a temporary store and compares approved Markdown bytes. Local elapsed time includes the replay and simulated approval. See [live validation](live_validation.md) for provider results. Independent model grading and human pilot timing remain open.

## LangSmith benchmark

Run `uv run --locked python -m notebooks.benchmark` from the checkout. The local LangSmith SDK evaluates six cases without API keys. Two run the original synthetic workflows. Four change one piece of evidence each. The evaluator requires both the expected match count and the expected failure categories. A passing negative control means the scorer caught the injected error.

| Case | Expected matches | Expected failures |
| --- | ---: | --- |
| Physical and subscription workflows, each | 19/19 | None |
| Changed billing or wrong source, each | 18/19 | Missing reference and unsupported claim |
| Invented news in the intentional gap | 19/19 | Unexpected gap content |
| Removed restriction | 18/19 | Missing reference |

For an authorized hosted experiment, configure `LANGSMITH_API_KEY` in the private .env and set `LANGSMITH_ENDPOINT` and `LANGSMITH_WORKSPACE_ID` if required by the workspace. Keep general tracing disabled. Run `uv run --locked python -m notebooks.benchmark --upload`. This creates or checks the six synthetic examples in `week3-synthetic-v1` and records experiment metadata, case identifiers, counts, failure types, latency, cost and scores. Nested research tracing is disabled. Live briefs, source text and human approvals stay local.

These cases test the scoring rules and fixture workflows. They cannot measure real provider quality or compare prompts and models. Collect independent held-out references before drawing those conclusions.

## Building the datasets

1. Write offline cases before implementing each agent. Begin with fictional companies and fixed dates. Include duplicate brands, a tied shortlist, missing prices, conflicting plans, stale news, malicious page instructions, provider outages and repeated approval.
2. Build a dated reference set of public companies across markets. A human reviewer selects acceptable rivals and exclusions, captures source URLs and permitted excerpts, and labels the facts each passage supports. Record the reviewer, scope, dataset version and redistribution permissions.
3. Generate variations by changing buyer, geography, time window or missing fields. Review any model-generated labels against the sources before accepting them. Keep tuning examples separate from held-out evaluation cases.
4. For each case store the input, expected agent transitions, acceptable domains, expected fields, source IDs, permitted gaps, required audience sections and forbidden actions. Turn sanitized failures into regression cases with the corrected expectation.

## Agent checks

These are proposed engineering targets for calibration on the first dataset.

| Agent | Measure | Initial target |
| --- | --- | --- |
| Orchestrator | Fraction of runs following an allowed route, including interrupts, retries and final decision | ≥95% and zero unauthorized writes |
| Discovery | Mean number of distinct acceptable rivals in the first three divided by three, on cases with at least three verified matches | ≥85% |
| Collector | Retrieved required evidence items divided by available reference items, counting duplicates once | ≥90% |
| Analyst | Correctly extracted, supported facts divided by expected reference facts, counting omissions as misses | ≥90% |

Score ambiguous cases separately for correct escalation. Do not reward filling an intentionally missing field. Inspect fabricated extra claims even when all expected facts are present.

## Intake and concurrency checks

Use fixed expected fields for each input. Record explicit-field preservation, correct clarification decisions and the fraction of suggested plans users accept without edits. Treat acceptance as a usability signal. Never penalize a user for refining a suggestion.

| Fixture | Required result |
| --- | --- |
| “Slack” | Present a complete editable proposal, distinguish the company from suggestions and make zero research calls before confirmation. |
| “Mercury competitors” | Show a provisional statement and ask for the company identity. Block dispatch until resolved. |
| “Slack in India, exclude Teams, last 30 days” | Preserve every constraint through statement and form edits. Flag a conflict instead of silently changing the scope. |
| Equivalent form and query | Produce equivalent confirmed specifications. Editing invalidates stale confirmation. Double submission creates one job. |
| Four simultaneous requests | Hold three active, queue the fourth, pause one for review and start the fourth. Resume the paused thread once capacity is available. |
| Overlapping competitors | Use the same rival in two runs with different regions. Verify zero crossover of prices, citations, approvals, spend or exported artifacts. |
| Cancel, throttle and restart | Cancel one run without affecting others. Enforce shared rate limits and individual budgets. Recover a lost worker lease without duplicate saves. |

## Report checks

| Test | Pass condition |
| --- | --- |
| Citation coverage | Every factual claim has an inline citation. Every reference resolves to a source record and matching bibliography URL. No orphan references survive revision. |
| Evidence support | A reviewer verifies that the cited passage supports the claim, including price unit, region, date and qualifications. A material unsupported claim fails the trial. |
| Conflict and freshness | Both conflicting sources appear. Undated and out-of-window items are excluded from recent news. |
| Audience selection | Run the same fixture for each audience and one combined brief. Only requested sections appear, facts remain consistent and changing audience alone triggers no new searches. |
| Approval and export | Editing a claim, source or audience invalidates approval. Rejecting produces no report. Duplicate approval saves once. Exported bytes match the approved preview. |

For a negative citation test, attach a valid pricing link to a claim about a security feature. The URL check should pass and the evidence review should fail. This separates working links from factual support.

## Visualization checks

- Compare every plotted mark to its underlying row and cited evidence. Fail fabricated values, unsupported scores and missing units. Verify annual-to-monthly calculations and preserve the billing commitment.
- Test mixed units, unknown prices, conflicting evidence, missing target data and undated news. Verify a labeled fallback when the requested chart lacks comparable records.
- Open standalone HTML offline and resolve every relative image in the extracted Markdown bundle. Match exported values, citations and file digests to the approved preview.
- Extend [Playwright coverage](visual_testing.md) to chart labels, legends, mobile clipping, keyboard access to tables and static image fallbacks. Check the data independently of pixel comparisons.

## Running and reporting

Use pytest and mocked providers for deterministic checks on each change. Run opt-in LangSmith experiments on sanitized fixtures when changing prompts, models or routing. Compare human labels with model judgments on relevance, support and usefulness before relying on automated grading. Record disagreements for review.

Save dataset and prompt versions, model, provider mode, Git revision, counts, latency, cost, failures and corrections in the handoff. Report live smoke tests separately because public pages change. The pilot includes two users per primary audience. An unauthorized write blocks release regardless of other results.
