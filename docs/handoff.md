# Session handoff

**Repository workflow** — Push each commit to its upstream branch and verify synchronization.

## 2026-12-30 · Phase 5 · Results publication

[Scorecard and raw timings](phase5_results.md) for 6a369ac. The combined run passed 258/258 in 75.65 seconds with two SDK warnings and zero skips. All six synthetic checks passed across ten repetitions. The two live Zoom attempts used 14 model calls costing USD 0.0108432 and 22 searches with unmeasured cost. The US hosted dataset check still returned HTTP 403. No pilot participants or confirmed end-to-end passes. Keep Phase 5 open.

## 2026-12-30 · Phase 5 · Google Meet audience and LangSmith SDK

[Google Meet audience verification](live_validation.md#google-meet-audience-replay) completed on the same-day pricing draft. All four products now have cited features, pricing and audience information. Reviewed the HTML at 1440 and 390 pixels. No approval or pilot score.

The [LangSmith SDK benchmark](evaluation_strategy.md#langsmith-benchmark) passed six local cases. The physical workflow took 50.23 ms and the subscription workflow took 16.74 ms in one run. Both matched 19/19 facts. Wrong billing, wrong source, invented news and missing restrictions were detected. Zero paid calls. No model or prompt comparison. The confirmed US endpoint returned HTTP 403 for dataset and workspace access with the configured key. No hosted dataset or experiment was created.

`uv run --locked --group visual --group notebooks pytest -q tests/test*.py tests/visual/browser_checks.py` passed 258 tests in 72.80 seconds with two SDK warnings about ast.Str and the beta upload switch. Ruff passed for app.py, src, tests and notebooks/benchmark.py. Next restore workspace access for the synthetic upload. Keep human review, the ten-user pilot and held-out grading separate.

## 2026-12-30 · Phase 5 · US subscription pricing replay

[All four rates](live_validation.md#zoom-pricing-replay) are present in a separate unapproved Zoom preview. Used the selected Zoom currency, Whereby’s monthly host terms, Google’s two-page suite evidence and the US Teams listing. This reused the earlier checked non-price evidence. No paid provider calls or uploads. Google Meet audience support and human acceptance remain open.

`uv run --locked --group visual --group notebooks pytest -q tests/test*.py tests/visual/browser_checks.py` passed 254 tests in 75.68 seconds. Ruff passed. Inspected the standalone table at widths of 1440 and 390 pixels and verified both Google references and the absence of a misleading price chart.

## 2026-12-30 · Phase 5 · SaaS collection and Zoom rerun

Added [local Chromium capture](../README.md#rendered-saas-pages), market filtering, plan-specific evidence, comparison tables and regression tests. [Zoom results](live_validation.md#zoom-rerun--2026-12-30) cover features for four products, audience for three and price for one. The unrelated Microsoft 365 limit is gone. After the live run, local checks rejected two mismatched locales and one release index snippet. Verified the revised preview without approving or publishing it. Seven model attempts cost USD 0.0044728 plus unmeasured search credits. No retries or trace uploads.

`uv run --locked --group visual --group notebooks pytest -q tests/test*.py tests/visual/browser_checks.py` passed all 251 tests in 79.23 seconds, including ten new subscription checks. Ruff passed for app.py, src and tests. Next obtain region-confirmed US billing evidence and a named Google Meet buyer segment. Independent human labels and live acceptance remain open before LangSmith benchmarking.

## 2026-12-30 · Phase 5 · Live validation

[Review the two live cases](live_validation.md). The approved Eylys export matched all four current offers and 26 feature excerpts. Positioning remains unresolved. Zoom discovery returned eight alternatives. The new draft missed all four prices and attributed a Microsoft 365 constraint to Teams. No approval or external trace upload. Seven model calls cost USD 0.0063704 plus unmeasured search credits. Start with a regression test for cross-plan attribution before another paid run.

## 2026-12-30 · Phase 5 started · Offline baseline

Codex started evaluation on the working tree based on dbfe373, including pending report and intake changes. [Notebook 08](../notebooks/08_agent_evaluations.ipynb) and the [offline runner](evaluation_strategy.md#offline-baseline) use custom-replay-v1. No model, runtime prompt, live provider or trace upload was used. Provider cost was USD 0.

| Synthetic case | Precision at three | Facts matched | Expected gaps preserved | Local elapsed |
| --- | --- | --- | --- | --- |
| Eylys India | 3/3 | 19/19 | 1/1 | 47.4 ms |
| Nimbus India | 3/3 | 19/19 | 1/1 | 15.3 ms |

Both cases passed with simulated approval and reopened Markdown downloads. Times are one local run. The first scorer incorrectly required a status for supplemental limitations. It now checks their text and URL directly. The deliberate SaaS billing error reduced matches to 18/19 and flagged both a missing annual offer and an unsupported monthly commitment.

The first combined run passed 237 tests and failed four Chromium comparisons. The current intake focus and report columns had changed. Reviewed 14 refreshed references across 1440 and 390 pixels, including head-to-head comparisons, missing evidence and stacked mobile cards. Kept the pixel tolerance unchanged. The rerun with `uv run --locked --group visual --group notebooks pytest -q tests/test*.py tests/visual/browser_checks.py` passed all 241 tests in 70.09 seconds with zero failures or skips. Ruff passed for the app, package, tests and changed notebook code.

Next complete the two [live acceptance cases](release.md#acceptance-before-evaluation) with approved budgets and human review. Collect independent labels before comparing prompt and model versions. LangSmith upload requires opt-in. The ten-person pilot has no recorded results.

## 2026-12-30 · Shortlist approval visibility

The approval control appears above the evidence cards after ranked discovery. Fewer than three qualifying results show a count and recovery guidance. Source-only search explains how to reach ranked discovery. Twelve focused tests passed, including zero to three matches. Offline Chromium checks verified disabled and enabled states at 1440 and 390 pixels.

## 2026-12-30 · Phase 4.3.5 · Custom briefs and approved exports

- **Create review draft** stores the confirmed scope, selection reasons, checked excerpts and disputed entries in the local review queue. The draft expires after 24 hours. Reader changes, revision and preview reuse this snapshot without another provider call. Approve the exact Markdown, HTML and ZIP files to retain them after restart.
- Custom briefs compare the target and three approved rivals. Price charts group matching terms, feature matrices use short source phrases and timelines require five dated reports. Unsupported or disputed entries remain visible outside charts and conclusions.
- All 168 tests passed together. Seven focused tests passed again after wording edits. Ruff passed for the Python code and [Notebook 09](../notebooks/09_end_to_end_research.ipynb), which ran with both synthetic cases in a fresh kernel. Inspected the updated intake screenshots and approved standalone HTML at 1440 and 390 pixels. Adjusted spacing for long product names in the mobile matrix. Checked downloaded bytes against previews after restart.
- [Live acceptance](release.md#acceptance-before-evaluation) remains open before Phase 5. No live lookups or paid provider calls were made. Synthetic examples use fictional offers and reserved example URLs. Run Eylys India and a second SaaS product with approved budgets, verify actual vendor ownership and claims, then record provider coverage, gaps, cost and elapsed time.

## 2026-12-30 · Phase 4.3.4 · Verification and bounded retries

- Custom collection checks source passages, field relevance and product identity. It separates contradictory offers and explicit opposing feature statements from supported evidence. Review linked sources for semantic accuracy, paraphrases and region fit.
- [One optional retry](../README.md#live-product-search) runs only for unresolved fields, with a maximum of eight model requests across both passes. The shared budget still applies. The default remains a single pass. Unresolved conflicts retain their citations.
- All 162 tests passed together, including notebooks and the Chromium suite. Ruff passed for app.py, src and tests. Also checked the retry disclosure and conflict view with offline fixtures at 1440 and 390 pixels. No paid provider calls. Live Eylys and SaaS validation is outstanding.
- Next is [4.3.5](release.md#phase-43-generalized-live-agentic-research) for audience-specific briefing, revisions and approved exports. Use supported entries only for claims. Keep conflicts and missing evidence visible. Custom evidence is still session-only.

## 2026-12-30 · Phase 4.3.3 · Parallel custom collection

- After shortlist approval, [review vendor pages and authorize collection](../README.md#live-product-search). Results stay in session, ordered by target and selected competitors. The user confirms vendor ownership. Discovery links never automatically become official price sources.
- Static Product offers preserve one-time item prices, variants and dates. Subscription cards require explicit terms. India retains INR offers only. Redirects, unsupported layouts and missing evidence leave gaps. Search and model usage is bounded per confirmation. No live provider calls were made during verification.
- All 158 tests passed together, including notebooks and Chromium journeys. Ruff passed for app.py, src and tests. Separately inspected the custom evidence screen with offline fixtures at 1440 and 390 pixels. Verify real Eylys India and SaaS cases before accepting the live workflow.
- Next is [4.3.4](release.md#phase-43-generalized-live-agentic-research) for claim checks, conflicts and bounded retries. Durable custom resume and brief export remain open.

## 2026-12-30 · Phase 4.3.1 and 4.3.2 in progress

Custom products now support local identity editing, optional OpenRouter suggestions and a separately confirmed Tavily, Context.dev and Exa discovery run. Review quoted mentions, replace alternatives and approve three in the Streamlit session. The single Tavily search remains available. See [live product search](../README.md#live-product-search) for limits.

Offline verification covered Eylys India, fictional SaaS, ambiguity, aliases, exclusions, invalid quotes, outages, budget exhaustion and approval changes. Across runs, 142 regular tests and 7 browser checks passed. Refreshed and reviewed the desktop and mobile fields and statement screenshots. Ruff passed for app.py, src and tests. Notebook lint still reports existing issues in 07 and 10.

No paid calls were made. Verify real provider coverage, product identity, relevance and regional availability before accepting the live cases. Custom approvals are session-only. Durable resume, collection, claim verification and export remain open for [Phase 4.3](release.md#phase-43-generalized-live-agentic-research).

## 2026-12-30 · Phase 4.2 · Direct vendor pricing

- New Asana collection uses official price cards only. Pricing is outside provider search and model extraction. The remaining two search categories allow up to 12 search attempts across the shortlist. An unavailable page leaves a gap.
- Verified the Jira US calculator at 10 users, both ClickUp billing settings and the Trello US page. Jira's annual team total stays separate from per-user offers. ClickUp's dollar sign is interpreted as USD in the US view and marked as inferred. Chromium is required for interactive settings. See the README for installation. Static retrieval may only show defaults.
- Created a separate local review using refreshed pricing and prior non-price evidence. Verified 21 pricing rows and four price charts, HTML and ZIP previews. No additional paid provider calls. Reviewed desktop and mobile screenshots. Ruff and 126 isolated tests passed, including fresh notebook kernels and browser tests. Other vendors' layouts have not been live-tested.

## 2026-12-30 · Phase 4.1 · Live pricing follow-up

The fresh Asana run yielded 30 pricing rows across three competitors. A parenthesized annual price inherited the preceding monthly basis. The parser now recognizes explicit annual totals. Offline replay produced five corroborated Trello rates, with Jira and ClickUp still requiring review. A separate corrected draft retained all 30 rows. Verified Streamlit, HTML and ZIP, Ruff and 107 non-notebook tests. No additional provider calls.

## 2026-12-30 · Phase 4.1 · Pricing by plan

- New reports include a cited pricing table across Streamlit, Markdown, offline HTML and ZIP. Pricing searches prioritize vendor pricing paths. Deterministic passage checks recover additional rates in the returned excerpts. The provider attempt and spending limits are unchanged.
- Reconciliation now compares monthly equivalents within the same commitment using exact totals. Updated the old year-versus-month test to check agreement and a one-cent conflict. The lowest corroborated entry candidate per vendor can appear alongside a differently named tier. See the [comparison rules](report_visualizations.md#pricing-decisions).
- Replayed saved Asana evidence into a separate local draft. Verified 18 table rows for three competitors in Streamlit. Prices remain uncorroborated. No live provider calls or edits to prior reports. Confirm a fresh shortlist to measure new search coverage.
- Reviewed desktop and mobile baselines. Ruff passed and all 121 locked tests passed, including eight fresh notebook kernels, browser journeys, offline HTML and PNG verification.

## 2026-12-30 · Phase 4 · Briefing and reviewed exports

- Canvasport and Asana now share five reader views, additional stakeholder sections, selected baseline comparisons, numbered sources and chart decisions. Readers and recommendations can change without collecting again. Previously approved Markdown remains downloadable. Only new snapshots can serve as baselines.
- Select optional HTML and ZIP formats during review. Approval checks the draft and file digests. Restart and tamper tests cover exact-byte downloads. Kaleido needs Chrome or BROWSER_PATH. Tables ZIP is a separate preview when static rendering fails.
- Replayed an edited subset of saved public excerpts for Jira, ClickUp and Trello in temporary storage. Checked 27 references against 11 distinct bibliography entries in [the example](../examples/asana.md). All retained links returned HTTP 200. Excluded a ClickUp positioning page that returned 404. No paid calls or changes to stored research. Live recollection and human acceptance remain untested. The current collectors have no comparable target metrics.
- Reviewed desktop and mobile screenshots, including network-disabled HTML. Ruff and all 118 locked tests passed. The suite covers all eight notebooks in fresh kernels and verifies the three PNG files in the ZIP using local Chromium.

## 2026-12-30 · Phase 3 · Confidence and precision

- The last live run returned 11 fields with excerpts, including a generic ClickUp workflow description and a Trello benefit interpreted as an Unlimited tier. Offline replay with the new rules removed the unsupported feature and preserved the Standard plan. All three products still have pricing gaps. No live calls or draft edits during this change.
- New profiles save per-field evidence scores and explanations. See the 0–3 rubric in the README. Distinct pages can share a publisher. News is capped at 2. These are rules for triage and require human review.
- Reviewed desktop and mobile coverage screenshots. Ruff and the locked suite passed all 108 tests. Live coverage under these rules remains unmeasured.

## 2026-12-30 · Phase 3 · Passage selection and offer parsing

- The preceding live run produced excerpts for 10 of 12 fields, including three pricing flags and generic news selections. Its diagnostics recorded eight quote mismatches. It remains in review.
- New research requests schema-constrained page and passage IDs. The collector checks the referenced text for concrete capabilities, audience signals and specific news developments before deciding what to retry. Plan-level rates and billing cycles appear beside the cited source excerpts. Unknown currencies and conditional pricing remain flagged.
- A read-only replay of the prior excerpts separated Trello and ClickUp billing options and rejected generic news for Jira and Trello. These rule-based checks can miss valid phrasing. The stricter model response format still needs a live run. No paid calls during this change.
- Ruff and the locked 100-test suite passed, including notebook kernels and desktop and mobile browser tests.

## 2026-12-30 · Phase 3 · Evidence coverage

- The original live retry completed with two Trello fields and no accepted Jira or ClickUp excerpts. That collector had no per-stage diagnostics. The earlier failure was consistent with a cached sample worker. The app now replaces stale pools and derives progress from saved profiles.
- The revised collector uses numbered passages, Pydantic validation, targeted queries, Tavily primary searches, Exa and Context.dev follow-ups, and a rule-based critic. The coverage matrix separates cited fields, review flags and gaps. Expand search details for rejection reasons on new runs.
- Mocked three-competitor evaluation produced 11 cited fields out of 12. The fixture deliberately lacks recent Jira news. This measures workflow behavior on synthetic inputs. The new collector still needs a live evaluation after charge confirmation.
- Reviewed desktop and mobile coverage baselines. Ruff passed. The locked suite passed 86 tests including notebooks and browser journeys. No additional paid calls during this change.

## 2026-12-30 · Phase 3 · Price checks and targeted retries

- The second collector prompt requests multiple cited pricing excerpts. The app groups explicit USD amounts by tier, unit, price period and billing cycle. It flags single sources, incompatible terms, incomplete offers and disagreements. A follow-up cannot erase earlier conflicting evidence.
- A second pass searches unresolved categories only. Failed extraction reuses available pages. Transport and content retries share the existing 18-search and six-model-attempt limits per shortlist. No paid calls were made.
- Ruff passed. The locked notebook, application and browser suite passed all 83 tests. Live quality, independent source coverage and analyst evaluation remain open.

## 2026-12-30 · Phase 3 started · Asana research

- Confirming three qualifying products queues an ordered SQLite shortlist. Three collectors run concurrently outside LangGraph transactions. The dashboard follows each branch. Review, recommendation edits, approval and Markdown export use the saved evidence.
- Each confirmation authorizes up to 18 Tavily attempts and six GPT-4.1 Mini attempts via OpenRouter, reserving up to USD 0.06 against the shared ledger. An interrupted branch becomes a visible gap on recovery to avoid replaying paid work. Completed profiles survive recovery.
- The first collector prompt requests exact excerpts. Checks cover official domains, product mentions, citation matching, pricing context and dated news. Review relevance manually. Cross-source price reconciliation, normalized observations and targeted retry remain open.
- Reviewed desktop and mobile Asana baselines. Ruff passed. `uv run --locked --group visual --group notebooks pytest -q tests/test*.py tests/visual/browser_checks.py` passed 69 tests. No paid calls. Live output quality and provider costs remain unmeasured for this phase.

## 2026-12-30 · Phase 2 · Three-provider comparison

- Pushed 4a7717e. Codex connected Tavily after local key setup. The Asana screen now compares providers using separate GPT-4.1 Mini extractions with the same query, up to five excerpts and six names each. The first Context extraction failed validation. Validate candidates individually and preserve valid siblings. No raw provider responses or credentials committed.
- Second run returned 10 pages each. Tavily took 274 ms, Context.dev 1779 ms and Exa 469 ms for search. Each supplied six supported names. Twelve distinct names yielded four qualifying matches from the six dated assessments. Tavily matched two, Context four and Exa three. Only ClickUp appeared across all three extractions. Scores and the boundary tie remain unchanged. These counts reflect assessment coverage. Independent relevance labels are still needed.
- Two live runs cost USD 0.0038868 on OpenRouter, bringing cumulative reported usage to USD 0.0052736 and reservations to USD 0.12. Search credits are separate. Review the newly surfaced products before expanding the fixed scope.
- Reviewed updated desktop and mobile Asana baselines. Ruff passed. `uv run --locked --group visual --group notebooks pytest -q tests/test*.py tests/visual/browser_checks.py` passed 63 tests with zero failures or skips.

## 2026-12-30 · Phase 2 · Public shortlist review

- Codex continued after 45ac766 with [Asana discovery](../README.md#asana-discovery) in Streamlit. The saved result uses provider attributions from run two below. Optional refresh reuses the live client and budget. No new paid calls during this change. Only the fixed public scope is enabled. No private notes, raw provider records or exports enter the saved example.
- Six assessments in asana.py use product links plus [G2](https://www.g2.com/articles/project-management-for-software-teams) and [TechRepublic](https://www.techrepublic.com/article/asana-alternatives/). These are provisional judgments. Jira and ClickUp scored 8. Trello and the proposed monday dev match scored 7. US coverage needs stronger evidence. No independent label set or precision claim. Selection is session-only.
- Mobile Escape left the sidebar in front of the controls. Testing a backdrop tap fixed the journey. Reviewed two new baselines. Ruff and `uv run --locked --group visual --group notebooks pytest -q tests/test*.py tests/visual/browser_checks.py` passed with 60 tests, zero failures or skips. Checked refresh using mocked credentials and transport.
- Next obtain independent labels and compare all three providers when Tavily is configured. Durable live review, arbitrary scope discovery and live reports are outstanding.

## 2026-12-30 · Phase 2 · First live discovery check

- Owner confirmed Context.dev and authorized $1 total for GPT-4.1 Mini on OpenRouter. Codex added the [opt-in Asana test](../README.md#optional-live-discovery-test) after 26a0a60. Local .env, ledger and credentials stay out of Git. No tracing or Tavily calls.
- Two runs with Asana, US project management for small software teams. Intake v1 and JSON lead extraction used openai/gpt-4.1-mini. Context.dev and Exa each returned ten links per run. The first test found no supported names using short excerpts. The second used highlights and longer excerpts from five links per provider. Search response times were 1737 ms for Context and 745 ms for Exa on that run. Raw provider data was not saved for redistribution.
- Both providers supplied mentions for Monday.com, ClickUp, Trello and Jira. Wrike and SmartSuite had cited Context mentions only. These are leads without a validated ranking or precision score. Four model calls cost $0.0013868 as reported. The ledger reserved $0.04. Search credit costs were not measured.
- Checked product pages for [Jira](https://www.atlassian.com/software/jira), [Trello](https://trello.com/), [ClickUp](https://clickup.com/), [monday.com](https://monday.com/), [Wrike](https://www.wrike.com/) and [SmartSuite](https://www.smartsuite.com/). Review SmartSuite carefully because the homepage emphasizes enterprise governance, risk and compliance.
- `uv run --locked --group visual --group notebooks pytest -q tests/test*.py tests/visual/browser_checks.py` passed 55 tests with zero failures or skips. Ruff passed. Live calls were separate.
- Next obtain independent candidate labels and connect verified identities to ranking. Tavily becomes necessary for the three-provider comparison. The Streamlit workflow and reports remain synthetic. The live CLI has no report writer.

## 2026-12-27 · Phase 2 · Provider replay and editable shortlist

- Codex continued Phase 2 with [notebook 01](../notebooks/01_search_providers.ipynb), [notebook 03](../notebooks/03_competitor_discovery.ipynb) and Streamlit shortlist review. The fixture now matches the report's US creative teams. Choose Proofharbor under **Leave out of the brief** and apply the revision. Inkpad replaces it, the range changes to USD 8–14 and the revised sources survive restart and export. The target has a separate unknown price observation.
- Hand-authored fictional records only. The replay adapters use [Tavily](https://docs.tavily.com/documentation/api-reference/endpoint/search), [Exa](https://exa.ai/docs/reference/search) and provisional [Context.dev](https://www.context.dev/search-api) field conventions. Local elapsed time and synthetic relevance cannot establish provider quality. No external dataset, credentials or paid calls.
- Intake and discovery prompts v1 in assistance.py use simulated model responses in tests only. The app runs deterministic fixture ranking. LangChain can suggest defaults and choose buyer or product focus for one scoped tool call. Identity resolution, independent evidence and fit labels still come from the fixture. A separate graph pause for uncertain matches remains open.
- The dropdown closed during Playwright scrolling. Replaced it with radio buttons, inspected six changed or new baseline images and reran without updates. `uv run --locked --group visual --group notebooks pytest -q tests/test*.py tests/visual/browser_checks.py` passed 50 tests including five fresh notebook kernels and four browser tests. Zero failures or skips. `.venv/bin/ruff check app.py src tests` passed.
- Next confirm Context.dev and an explicit spend ceiling before provider setup. Wire authorized providers outside checkpoint transactions, enforce spending and retry limits, and compare individual and combined results against independent human labels. No live or paid use authorized yet.

## 2026-12-27 · Phase 2 started · Offline discovery

- Codex started Phase 2 from 685a4e2 with reference cases in tests/test_discovery.py before implementing discovery.py and discovery_sample.py. [Notebook 03](../notebooks/03_competitor_discovery.ipynb) shows why adding a source creates a tie and requires a choice. The app still runs the Phase 1.2 sample.
- Canvasport discovery v1 uses original fictional records and example domains for teaching and tests. Fit judgments and independent sources are supplied by the fixture. These checks do not measure human agreement or provider quality. No model, runtime prompt, credentials or paid requests used.
- First model candidate is openai/gpt-4.1-mini. [OpenRouter pricing](https://openrouter.ai/openai/gpt-4.1-mini) lists $0.40 input and $1.60 output per million tokens. The [endpoint catalog](https://openrouter.ai/api/v1/models/openai/gpt-4.1-mini/endpoints) lists tools and structured outputs. Recheck before authorized benchmarking.
- `uv run --locked --group visual --group notebooks pytest -q tests/test*.py tests/visual/browser_checks.py` passed 38 tests, including four fresh kernels and both browser journeys. No failures or skips. After strengthening the input-order test, `.venv/bin/pytest -q tests/test_discovery.py` passed all nine and `.venv/bin/ruff check app.py src tests` passed after fixing import order.
- Next build mocked provider adapters and notebook 01. Confirm Context.dev before live integration. Ask before provider setup or spending. Model-assisted intake, LangChain discovery, graph and UI review, typed observations and human evaluation remain open.

## 2026-12-27 · Phase 1.2 concurrent offline requests

- Added a FIFO SQLite queue, a local worker pool with three configurable slots, expiring leases, per-request progress, cancellation and a dashboard. Each review releases its slot. A decision resumes the same LangGraph thread. The worker commits the local graph transition and job outcome together. Keep network calls outside that transaction in future phases.
- [Notebook 10](../notebooks/10_parallel_research.ipynb) holds three leases and queues a fourth request, releases a slot for review, cancels an active request and verifies isolation across restart. These are synthetic records. No provider throttling, paid calls or live performance claims.
- All 28 tests passed with the locked visual and notebook groups. Three notebooks ran from fresh kernels. Ruff passed. Checked four new dashboard and progress baselines at desktop and mobile widths. A mobile review click was interrupted by an elapsed-time rerun. Refresh now tracks status and record count changes. Tests also cover lease recovery, migration from the old runs table and rollback after a simulated approval failure.
- **Phase 2 preference** — Start with a small OpenAI model through OpenRouter. Recommend a specific model after checking availability, price and structured tool support. Ask the owner before paid use and when local credentials or provider setup are needed. Keep keys out of chat, notebooks and Git. Revisit model choice with fixture results.

## 2026-12-27 · Phase 1.1 offline intake

- Added the shared query and form editor, template reconciliation, field origins, clarification checks, display preferences and revision-bound confirmation. SQLite keeps confirmed scopes with the review or approved sample. Private notes remain in the session.
- [Notebook 02](../notebooks/02_research_intake.ipynb) compares the two paths and exercises conflicts and ambiguity. The parser uses local patterns and a known Mercury ambiguity. Only the reader changes the Canvasport fixture. No provider calls or chart dependencies.
- Ruff passed. The locked combined suite passed all 20 tests, including fresh kernels for 02 and 07 and both Chromium journeys. Reviewed six changed or new intake PNGs. The mobile reader dropdown closed during automatic scrolling, so the test now centers it before clicking. The final run compared all ten baselines without updates.
- Next is Phase 1.2. Move synchronous submission into the local queue and test four requests, cancellation, restart and isolation. The current submission lock covers a single app process.

## 2026-12-27 · Visualization planning

Approved [Pandas, Plotly and Kaleido](report_visualizations.md) for the reporting phase. Phase 1.1 remains next. Include display preferences in the draft and confirmed plan. Notebook 11 and the rendering dependencies are scheduled for Phase 4. No chart library was installed in this planning update.

The [first hosted visual test](https://github.com/mayankdedhia/market-research-agent-competitor-analysis/actions/runs/52113902890) passed.

## 2026-12-27 · Notebook 07 update

Notebook 07 now inspects the review interrupt and shows the recommendation before and after editing. Its final experiment defaults to reference images. The offline notebook test passed, and a second fresh kernel with `run_browser_checks = True` passed both Playwright cases and displayed two new screenshots. The next implementation step remains Phase 1.1.

## 2026-12-27 · Visual testing

- Added [Playwright checks and baseline review instructions](visual_testing.md). Run these for UI changes starting with the Phase 1.1 intake editor. GitHub Actions runs on pushes to main and pull requests.
- The first mobile run caught the clipped news column. Below 721 pixels the report now stacks competitor records. The exported Markdown keeps its table.
- `uv run --locked --group visual --group notebooks pytest -q tests/test*.py tests/visual/browser_checks.py` passed seven tests locally. Ruff passed. A temporary chart color change failed the comparison at 0.471% changed pixels, as intended.
- The first hosted run was queued at handoff. Check [Actions](https://github.com/mayankdedhia/market-research-agent-competitor-analysis/actions/workflows/visual.yml) for its result. Local coverage is Chromium at two viewport sizes.

## 2026-12-27 · Phase 1 offline workflow

**Delivered** — Shared Python service, Streamlit app, LangGraph review interrupt, SQLite restart, three fictional product sheets in `src/market_research/reports.py`, Markdown sample and [notebook 07](../notebooks/07_human_in_the_loop.ipynb). See [run commands](../README.md#run-locally). No live calls or credentials required.

**Coding journal** — Codex implemented “develop notebooks in phases, then continue implementation.” The roadmap came first (d335bf0), followed by the shared workflow (d0ea495). Streamlit AppTest resolved relative paths from the test directory, so the test now uses the parent app path. Keep notebook decisions isolated from the real local store.

**Checks** — `uv run --group notebooks pytest -q` passed all five tests, including fresh-kernel execution, AppTest, reopen, stale and duplicate approval, rejection and expiry. Ruff passed and the local Streamlit health endpoint returned ok. Browser access was unavailable for visual inspection. The citations point to synthetic records within the report. No live evidence quality or latency claims.

**Next session** — Phase 1.1. Implement the shared short-query and structured intake editor with field origins and ambiguity handling, then notebook 02. Keep the fixture identity clear until live providers are available. Background scheduling follows in 1.2.

## 2026-12-27 · Phase 0 archive

**Delivered** — Approved primer, product decisions, proposed architecture, evaluation protocol and phased release plan. This is a planning checkpoint. No application, research dataset, live sample, model run or evaluation score exists yet.

**Planning update** — Added the [evaluation strategy](evaluation_strategy.md) and [UI plan](ui_ux_plan.md). The default is one primary audience per report. Additional stakeholder sections are optional. The approved intake and concurrency plan covers short queries, suggested statements, structured edits, plan confirmation and three active jobs by default. See Phases 1.1 and 1.2 in the [release plan](release.md). Test inline citations, source support and exported links from the first offline fixture onward.

**Original handoff** — Begin Phase 1 in this directory. Read the README and architecture, inspect Git status, scaffold Python with uv, then write the approval and resume tests before connecting the Streamlit workflow. Use synthetic data and no credentials. Finish with a locally downloadable three-rival fixture brief labeled synthetic.

**Open decisions** — Confirm Context.dev is the intended Context API before live integration. Benchmark chat models, confirm authorized spend, and test the proposed resource limits. Measure the three-hour baseline and 8/10 target during the pilot. Automated monitoring and external distribution are outside the first release.

## Development journal

| Input or observation | Decision and reasoning | Verification |
| --- | --- | --- |
| User asked for the primer before framework selection and accepted the proposed wording | Measure a reviewed, exported brief, including human review time | Primer accepted in planning conversation |
| User asked for stateful research and human control over writes | Authorize temporary checkpoints at start, bind final approval to exact output | Restart and replay tests pending |
| Five reader groups need different decisions | Reuse evidence across five report views to avoid repeated research | Audience pilot pending |
| User requested an editable, complete statement from minimal input | Mark suggested fields and clarify only blocking uncertainties before confirmation | Intake and concurrency fixtures planned |

## Records to maintain at each handoff

- Phase, date, commits, files changed and last working demo path.
- Coding tool used, sanitized prompt text, resulting change, human correction and lesson learned. Keep coding prompts separate from runtime agent prompts.
- Dataset origin, retrieval date, license or use limits, prompt and model versions.
- Exact test commands, passed, failed and skipped counts, links to sanitized results and unresolved issues.
- Next smallest task, prerequisites and acceptance check. Never commit secrets, local databases, private reports or unredacted traces.

## Planning checks

- Python Markdown scan passed for all three relative links and balanced code fences across four documents.
- `git check-ignore .env storage/runs.sqlite .streamlit/secrets.toml` matched all three paths.
- `git diff --cached --check` passed. Application tests and live provider checks are pending implementation.
