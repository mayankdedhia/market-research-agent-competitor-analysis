# Release plan and evaluation

[Phase 5 results · 30 December 2026](phase5_results.md) — 258 tests passed. Both live cases remain open and the timed pilot has not started.

Follow the [notebook roadmap](notebooks.md) alongside each phase. Execute each new notebook from a fresh kernel before handoff.

Build one demonstrable workflow at a time. Add fixture tests for each agent during its implementation phase and run the combined suite in Phase 5. At each milestone, run the listed checks, record actual results and blockers in the handoff, review the diff for secrets and client data, then commit and push small coherent changes. Keep offline checks independent of provider keys.

For every UI change, follow the [visual testing workflow](visual_testing.md). Exercise both viewport widths, inspect changed baselines and record results before handoff.

| Phase | Deliverable | Exit check |
| --- | --- | --- |
| 0 · Plan | Primer, architecture, evaluation, handoff | Product primer accepted, local links checked and public branch verified |
| 0.1 · Evaluation design | [Agent metrics and dataset plan](evaluation_strategy.md) | Define reference labels and negative cases before each agent is implemented |
| 0.2 · Interface design | [Screen plan and citation contract](ui_ux_plan.md) | Check short-query suggestions, editable scope, dashboard and stakeholder sections |
| 1 · Offline workflow | uv project, schemas, three fictional rivals, Streamlit form, deterministic graph, SQLite resume and approved Markdown export | Restart during review, reject without a report, edit and approve, resume twice with exactly one saved version |
| 1.1 · Intake | Session-only statement and form editor with field origins, local defaults and confirmation preview | Test name-only input, ambiguous identity, preserved edits and duplicate submission without live search |
| 1.2 · Concurrent requests | Background worker, queue, dashboard and per-run checkpoints | Submit four synthetic requests, pause and resume one, cancel another and verify isolation after restart |
| 2 · Discovery | Model-assisted intake, LangChain discovery agent, three provider adapters, ranking and editable shortlist | Replay duplicates, ambiguous targets, ties and outages. Verify each authorized provider separately and compare combined results against human candidate labels |
| 3 · Research | Parallel collection, analyst, source validation and targeted retry | Check dates, conflicting prices, missing tiers, hostile page instructions and partial failures. Confirm one slow rival cannot erase other results |
| 4 · Briefing | Orchestrator synthesis, five audience views, selected baseline comparisons and final review | Run a public company end to end, inspect citations and export a reviewed sample covering three competitors with an as-of date and source manifest |
| 4.3 · [Generalized live agentic research](#phase-43-generalized-live-agentic-research) | Run the full workflow for user-selected physical products and SaaS subscriptions | Complete the Eylys India case and a second SaaS case outside Asana before Phase 5 |
| 5 · Evaluation | Offline regression suite, redacted LangSmith experiment and timed user pilot | Publish actual pass counts, failure categories, latency and costs. Record unmet targets openly |
| 6 · Delivery | Setup guide, dataset notes, prompt and iteration history, observations and Loom outline | Reproduce from a clean checkout, verify example links and rehearse the demo. Project owner records Loom |

## Future phase · Role-based personalization

Keep research planning focused on the product, buyers, market and research objective. At brief review, let readers request deeper analysis from the same evidence. Possible sections include strategic threats for executives, changes and evidence gaps for analysts, differentiation opportunities for founders, client trade-offs for consultants and campaign angles for social media agencies. Verify that changing readers preserves the underlying facts and citations and requires fresh approval. Scheduling is deferred.

## Phase 4.3 Generalized live agentic research

**Implemented through 4.3.5, with live acceptance pending before Phase 5.** Carry the confirmed product and market through the entire workflow. Keep Canvasport available as an explicit offline sample and Asana as a regression case. A failed live run must report the failure or evidence gap without substituting a sample.

1. **4.3.1 · Product intake.** Resolve the product, brand, category, buyer and geography from intake. Ask for clarification when identity is uncertain. Preview the public scope, providers and spending limits before authorizing live work.
2. **4.3.2 · Competitor discovery.** Discover alternatives through Tavily, Exa and Context.dev. Deduplicate aliases, remove the target and respect exclusions. Use model-assisted ranking with cited reasons. Let the user replace candidates and approve one to three competitors before collection.
3. **4.3.3 · Parallel collection.** Collect pricing, features, positioning and dated news in parallel. Capture official prices with source, date, currency, variant and unit. Distinguish one-time purchases from recurring charges and retain subscription billing terms.
4. **4.3.4 · Verification.** Check claims against source passages, retry unresolved fields within the approved budget and show remaining gaps or conflicts. Preserve verified evidence from successful branches.
5. **4.3.5 · Brief and export.** Generate the brief with numbered citations, appropriate visualizations and a source list. Support revision, explicit approval and Markdown, HTML and ZIP export.

### Acceptance before evaluation

- **First live case — Eylys Eye Massager in India.** Start from the product query in Streamlit. Review and approve three relevant alternatives available in India. Verify product features and check INR prices per item against vendor pages. Flag unavailable prices and avoid monthly subscription conversions. Open the approved export and trace claims to their sources.
- **Generalization check — a SaaS product other than Asana.** Repeat the same workflow with a new input, without adding product-specific code or a fixed shortlist. Check plan tiers, billing periods and per-user units where applicable.
- **Regression checks.** Replay both categories offline. Test ambiguous identity, a provider outage, missing prices, unsupported claims and a shortlist change. Verify that the confirmed target survives review, resume and export. Record live evidence, gaps, cost and elapsed time in the handoff before starting Phase 5.

## Visualization milestones

Follow the [report visualization strategy](report_visualizations.md) across phases.

| Phase | Completion check |
| --- | --- |
| 1.1 | Preserve automatic, selected or table-only preferences in the confirmed scope. |
| 2 | Define typed observations and distinguish the target from the three ranked rivals. |
| 3 | Trace normalized values to public evidence and reject incompatible comparisons. |
| 4 | Run notebook 11 and review Plotly views in Streamlit and standalone HTML, plus Markdown with Kaleido images. |
| 5 | Check source support, calculation accuracy, missing data, accessible fallbacks and desktop/mobile visual regressions. |

## What the user receives

The opening paragraph answers the selected decision question. Include a target column when comparable evidence is available. The three-rival comparison follows this format. The cells below are instructions for the renderer, not research findings.

| Comparison | Rival 1 | Rival 2 | Rival 3 |
| --- | --- | --- | --- |
| Why selected | Buyer overlap | Buyer overlap | Buyer overlap |
| Pricing | Tier, unit, date, link | Tier, unit, date, link | Tier, unit, date, link |
| Core features | Cited capabilities | Cited capabilities | Cited capabilities |
| Positioning | Audience and promise | Audience and promise | Audience and promise |
| Recent news | Date and link or gap | Date and link or gap | Date and link or gap |

Place linked citation numbers beside each factual claim, including table cells. Close with the primary audience’s implications, any requested stakeholder sections, open questions and one numbered bibliography. Follow the [citation and export contract](ui_ux_plan.md#citation-and-export-contract). For the public example, start with a project management product for small software teams. Let discovery select rivals. Check links and remove confidential inputs before committing any sample.

## End-to-end acceptance

Recruit ten users, two from each audience, each completing one predefined case. Capture the usual manual completion time first. Start timing when the user begins typing a query or filling the form and stop when the downloaded file opens. Count queue time, review, retries, edits and interruptions. Keep abandoned, failed and partial runs in the denominator.

A pass requires all of the following.

- Elapsed time strictly below 900 seconds, with explicit approval and a successful export.
- Three distinct relevant competitors. All four research fields appear for each, with honest gaps allowed. Each rival has supported features and positioning, and a price, verified sales-contact policy or explicit unresolved pricing gap.
- A reviewer verifies relevance and factual support against the cited passages. A material unsupported claim fails the case.
- The user answers yes to “Would you share this version with your intended audience without further research or rewriting?”

**Release target** — At least 8 passes out of 10. An unauthorized write blocks release regardless of score. Report raw results by audience, elapsed times, corrections and reasons for failures. Ten trials are a pilot and cannot establish reliability for every audience.

## Regression and evidence plan

1. Start with hand-authored synthetic fixtures covering a clean comparison, alias collisions, a tied shortlist, a regional mismatch, stale news, contact-sales pricing, contradictory sources, timeouts, malicious instructions and approval replay. Freeze the clock and avoid network calls.
2. Store case ID, public scope, audience, as-of date, acceptable rival set, exclusions, evidence IDs, expected gaps and permitted transitions. Document provenance, collection date, allowed use and redactions for each dataset. Keep raw provider responses private unless redistribution is permitted.
3. Assert schema validity, domain uniqueness, attribution, date-window checks, budget caps, branch isolation, expiry, approval invalidation and idempotency. Compare selected rivals to human labels using precision at three. Audit claim support separately from link existence.
4. Run the same approved cases through [LangSmith evaluation](https://docs.langchain.com/langsmith/evaluation) with prompt version, model, graph revision and provider mode recorded. Compare failures, tool usage, duration and cost per completed brief. Use sanitized fixture traces only with opt-in. Keep live user decisions separate from automated scores.
5. Repeat a small dated live smoke test after provider changes. Record the actual date and evidence, allowing for legitimate changes to the candidate set.

## Loom walkthrough for the project owner

- **0:00–0:30** — Introduce the user decision and the completion target.
- **0:30–1:30** — Start a live run, explain discovery and show one cited finding.
- **1:30–2:30** — Show the shortlist, correct a finding, approve and open the downloaded brief. Use a labeled previously completed run if needed for timing.
- **2:30–3:30** — Show a coding prompt, resulting diff, test that changed the design, actual evaluation results and one remaining limitation.
