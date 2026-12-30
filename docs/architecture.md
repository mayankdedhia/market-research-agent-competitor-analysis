# ADR 001 — Competitor research and human review

**Implemented workflow · Phase 5 · 30 December 2026**

The local Streamlit app helps one researcher compare a target with up to three rivals. Python services run discovery, collection and evidence checks. A LangGraph review loop pauses for a decision and resumes from SQLite. The researcher controls what gets saved as an approved report.

[System components](#system-components) · [User journey](#user-journey) · [Agent workflow](#agent-workflow) · [Concurrency](#concurrent-requests) · [Review and export](#control-flow) · [Evaluation](evaluation_strategy.md#evaluation-architecture)

## System components

The app has two routes into the same review service. Custom research submits checked profiles. Asana submits selected domains for background collection. Canvasport supplies offline fixtures.

```mermaid
flowchart TB
  UI["Streamlit · scope and human decisions"]
  UI --> C["Custom research"]
  UI --> Q["Research service and job queue"]
  C -->|Checked profiles| Q
  Q --> A["Asana collection"]
  A --> L["Live research tools"]
  C --> L
  L --> S["Tavily · Context.dev · Exa"]
  L --> M["OpenRouter"]
  L --> P["Public page readers"]
  Q --> R["Brief builder"]
  R --> G["LangGraph review"]
  G -->|Approved| E["Markdown, HTML or ZIP"]
  G <--> DB[("SQLite checkpoints")]
  Q <--> J[("SQLite jobs and files")]
```

Arrows show dependencies. The [research service](../src/market_research/service.py) owns the queue, compiles the review graph and checks approved files. The [report modules](../src/market_research/reports/) build the comparison, reader-specific recommendations, charts and downloads. LangSmith runs separately in the [evaluation harness](evaluation_strategy.md#langsmith-benchmark).

## User journey

### Intake and confirmation

The researcher can edit a proposed statement or use structured fields. Optional product suggestions send the name and geography to OpenRouter. Private notes stay in the session. The diagram shows when each route first enters the queue.

```mermaid
flowchart TB
  I["Custom product or subscription"] --> P["Edit and confirm scope"]
  P --> D["Discover and approve 1–3 rivals"]
  D --> V["Confirm pages and retry choice"]
  V --> C["Collect and review evidence"]
  C -->|Create review draft| Q["Queue draft"]
  A["Asana · saved discovery"] -->|Confirm 3 rivals| B["Queue live collection"]
  B --> R["Review brief"]
  F["Canvasport · confirm sample"] --> Q
  Q --> R
  R -->|Preview and approve| E["Save and download"]
```

For [custom research](../README.md#live-product-search), changing the scope, shortlist or URLs invalidates dependent results. The researcher can inspect gaps before committing a draft. A supported same-brand replacement for an Indian product creates a separate draft with the replacement's own evidence.

[Asana discovery](../README.md#asana-discovery) opens saved results. Confirming the shortlist authorizes live collection. The [Canvasport sample](../README.md#offline-sample) uses fictional data and supports changing the lineup during review.

## Agent workflow

The custom workflow combines model judgments with deterministic checks. A reviewer chooses the rivals even when the ranking is clear.

```mermaid
flowchart TD
  S["Discover rivals for the confirmed scope"] --> H["Human approves rivals and pages"]
  H --> O["Read vendor offers"]
  H --> M["Search and select passages"]
  O --> V["Check product, region and terms"]
  M --> W["Validate excerpts and sources"]
  V --> T["Combine evidence by product"]
  W --> T
  T -->|Gaps and retry authorized| F["Recheck affected fields once"]
  F --> J["Retain supported facts and flag conflicts"]
  T -->|No follow-up| J
  J --> U["Human reviews gaps and requests draft"]
  U --> R["Build cited comparison"]
```

The [custom collector](../src/market_research/custom_collection.py) preserves supported fields during the optional second pass. Repeating a disputed price cannot resolve the conflict. The [Asana collector](../src/market_research/collection.py) uses a rule-based critic to target missing product or news evidence. Its follow-up can reuse retrieved pages after extraction fails.

### Selection and evidence rules

- **Fit.** Inspect buyer overlap, substitution, geography and the supporting sources. The [offline ranker](../src/market_research/discovery.py) requires at least 3 points for substitution and 7 overall. Live model scores still need human judgment.
- **Prices.** Match the product, market, variant, currency, unit and commitment. Keep a one-time purchase separate from a monthly equivalent. Check the exact plan before attributing a restriction to a product in a bundle.
- **Evidence.** A citation lets the reader check meaning. An unconfirmed feature means the reviewed sources did not establish it. Keep missing, skipped and disputed fields visible. Check publication dates against the selected news window.
- **Market share.** The Asana example uses a separate worldwide snapshot of tracked customer records. Its denominator differs from the selected US buyer segment.

## Concurrent requests

The queue limits simultaneous jobs. A separate pool handles concurrent work inside a job. This example follows one Asana request while all three default worker slots are occupied.

```mermaid
flowchart TB
  Q[("SQLite queue")] --> W["3 active jobs by default"]
  Q -.-> N["Fourth job waits"]
  W --> A["One Asana job"]
  A --> T["Asana"]
  A --> B["Rival 1"]
  A --> C["Rival 2"]
  A --> D["Rival 3"]
  T --> J["Join profiles and gaps"]
  B --> J
  C --> J
  D --> J
  J --> R["Pause for review and free slot"]
```

[Workers](../src/market_research/worker.py) claim jobs with expiring leases. Set `RESEARCH_SLOTS` to change the default. For Asana, up to four collection threads post progress to the lease owner, which writes to SQLite. If a lease expires after dispatch, a replacement worker flags an unfinished branch for review to avoid repeating paid requests.

Custom collection uses its own pool of up to eight tasks for page reads, searches and extraction before queueing. The queued snapshot needs no further provider calls. [Notebook 10](../notebooks/10_parallel_research.ipynb) demonstrates queueing with offline requests.

## Control flow

The human review loop has one LangGraph node, `review`. It interrupts with the draft and its digest. The app previews files while the graph is paused. The service queues the decision and a worker resumes the same thread.

```mermaid
flowchart TD
  D["Build versioned draft"] --> H["Pause for human review"]
  H -->|Revise| V["Rebuild with edits and clear previews"]
  V --> H
  H -->|Reject| X["Discard temporary draft and files"]
  H -->|Select formats| P["Preview files"]
  P -->|Return to review| H
  P -->|Approve and save| G{"Version and files match?"}
  G -->|No| H
  G -->|Yes| S["Persist approved version"]
  S --> E["Download reviewed files"]
```

Reader and recommendation edits reuse collected evidence. Changing live competitors requires a fresh shortlist. Markdown is always included. HTML, an image ZIP or a tables ZIP can accompany it. The service checks the file manifest before approval and verifies saved bytes on download. [Notebook 06](../notebooks/06_orchestrator.ipynb) prints the graph directly from the service. Its single node covers the review portion of this diagram.

## Data flow and memory

| Record | Location and lifetime |
| --- | --- |
| Unsubmitted edits, private notes and custom evidence before draft creation | Streamlit session |
| Confirmed jobs, scope, profiles, review checkpoints and temporary previews | Local SQLite, with a 24-hour expiry from job creation for unapproved work. Cleanup runs on service access. |
| Approved reports and file digests | Local SQLite across restarts. Prior reports enter supported comparisons only when selected. |
| Optional rendered vendor pages | Local capture directory. Custom collection accepts the exact URL within 30 minutes on the same UTC date. Old files can remain on disk. |

## Technology stack

| Responsibility | Implementation |
| --- | --- |
| Intake and routing | [Streamlit entry point](../app.py), [plan editing](../src/market_research/intake.py) and Pydantic contracts |
| Discovery | [Live ranking](../src/market_research/live_discovery.py) and [provider adapters](../src/market_research/providers.py) |
| Collection and verification | [Product offers](../src/market_research/vendor_prices.py), [subscription terms](../src/market_research/subscriptions.py) and [evidence checks](../src/market_research/verification.py) |
| Background work and review | Python threads, SQLite leases, LangGraph interrupts and SQLite checkpoints |
| Reporting | [Plotly charts](report_visualizations.md), Kaleido image rendering and [export packaging](../src/market_research/reports/exports.py) |
| Verification of the application | pytest, [Chromium checks](visual_testing.md), synthetic replays and [live audits](live_validation.md) |

## Five tools and limits

Tavily, Context.dev and Exa provide three search integrations. The fourth capability reads public pages. The fifth persists approved exports. Python code controls access to these capabilities. Search results and page contents supply evidence and cannot authorize a write.

Custom collection reads static HTML by default. A separate [Chromium command](../README.md#rendered-saas-pages) can capture a trusted JavaScript pricing page locally. The Streamlit app never starts a browser for an arbitrary submitted URL.

Discovery, collection and optional follow-ups have separate limits. OpenRouter calls share a configured spending cap. Search credits are separate. See the [custom collection limits](../README.md#live-product-search) and [Asana limits](../README.md#asana-discovery) before starting a live run.

This release supports one local operator. Shared hosting would require authentication, per-user access controls, managed storage and coordination across worker processes.
