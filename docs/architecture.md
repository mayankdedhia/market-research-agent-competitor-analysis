# ADR 001 — A bounded graph for competitor research

**Proposed · 2026-12-27** · The product primer is approved. Technical defaults below are proposals for a local, single-user release.

## User journey

Start with a short query or a structured form. The Orchestrator proposes an [editable research statement](ui_ux_plan.md#from-a-short-query-to-a-research-plan) and identifies suggestions. Confirm the scope, provider access, cost and retention before queuing research. Follow progress across requests, correct matches, inspect cited claims and approve the selected export previews before download.

## Intake and confirmation

```mermaid
flowchart TD
  Q[Short query] --> D[Orchestrator drafts statement and fields]
  F[Structured form] --> D
  D --> P[Review suggestions and unresolved fields]
  P -->|Edit or clarify| D
  P -->|Valid plan| E[Preview queries, time and cost]
  E -->|Confirm and start| R[Queue immutable RunSpec]
  E -->|Edit| P
```

The existing Orchestrator owns intake. Keep a session-only `PlanDraft` with the original query, typed fields, field origins, unresolved questions and revision. Apply edits to the same draft, preserve explicit values and regenerate the statement from the updated fields. If a text edit conflicts with a field, ask which to keep. Block submission while the statement and fields disagree.

Use local defaults and templates for a name-only request. Before using a remote model for intake, disclose the text to be sent and obtain authorization for any charge. Offer local form editing without model access. No discovery, web searches or durable run records before confirmation. Bind confirmation to the displayed revision and cost ceiling. Repeated clicks on one confirmation return the same run.

## Concurrent requests

```mermaid
flowchart LR
  UI[Streamlit dashboard] --> Q[SQLite request queue]
  Q --> A[Run A]
  Q --> B[Run B]
  Q --> C[Run C]
  A --> Pool[Shared provider limits]
  B --> Pool
  C --> Pool
```

- A local Python worker claims confirmed jobs in queue order using short SQLite transactions. Default to three active requests, configurable independently of the three competitor branches within each request. A fourth request waits. Streamlit reads progress across reruns.
- Give each job a unique run ID and LangGraph thread ID. Isolate checkpoints, source IDs, citations, traces, usage, approvals and artifacts by run. Share provider rate limits across all branches. Reserve costs against each run’s own authorized cap before dispatch.
- On a human interrupt, checkpoint and release the slot. Requeue the same thread after the matching decision. Scope changes require a fresh preview and confirmation. Discard superseded results. Cancellation stops new calls for that job and ignores late responses.
- Use expiring worker leases to recover interrupted jobs from checkpoints without duplicate active workers. Reject stale decisions and expired jobs. Count active research time against the run deadline. Include intake, queue and review time in the end-to-end pilot.

## Proposed agent architecture

### Agent workflow

```mermaid
flowchart TD
    A[User Research Request] --> B[Orchestrator Agent]
    B --> C[Competitor Discovery Agent]
    C --> D{Confident shortlist?}
    D -->|No| E[Human Review]
    E --> F
    D -->|Yes| F[Research Collector Agent]
    F --> G[Competitor 1]
    F --> H[Competitor 2]
    F --> I[Competitor 3]
    G --> J[Analysis Agent]
    H --> J
    I --> J
    J --> K[Evidence Validation]
    K --> L[Orchestrator Compiles Brief]
    L --> M[Human Approval]
    M -->|Revise| L
    M -->|Approve| N[Save and Export]
```

### System components

The orchestrator decides what to research and how to explain the findings. LangGraph controls which tasks can run, what each role can access and when a human must intervene. The diagram shows component dependencies. The [control flow](#control-flow) below shows execution order.

```mermaid
flowchart TB
  UI["Streamlit · scope, review and download"]
  subgraph Graph["LangGraph"]
    State["Shared run state · routing, budgets and interrupts"]
    subgraph Roles["Research roles"]
      O["Orchestrator"]
      D["Discovery"]
      C["Collector"]
      A["Analyst"]
    end
    V["Evidence validation"]
    W["Approval check and save_and_export"]
    State <--> Roles
    State <--> V
    State -->|Approved version only| W
  end
  UI <-->|Inputs, progress and decisions| State
  Roles --> Model["LangChain chat model"]
  D --> Search["Tavily · Context.dev · Exa"]
  C --> Search
  C --> Reader["Public page reader"]
  State <--> CP[("SQLite checkpoints · 24 hours")]
  W --> Reports[("SQLite approved briefs")]
  Reports -->|Download or selected baseline| UI
  State -.->|Opt-in redacted traces| LS["LangSmith"]
```

Only Discovery and Collector can query search providers. Only Collector can fetch pages. The Analyst and Orchestrator work from supplied records. The graph alone can invoke the report writer after review.

## Technology stack

| Layer | Proposed technology | Why it fits |
| --- | --- | --- |
| Runtime and dependencies | Python 3.12, uv, committed lockfile | Reproduce the same environment for the app, tests and evaluation runs. |
| Interface | Streamlit | Keep scope entry, progress, evidence review and download in one local app. |
| Background execution | Python worker and SQLite queue | Keep research running across Streamlit reruns and limit simultaneous requests. |
| Agents and tools | LangChain | Give each research role a limited tool set and a common model interface. |
| Orchestration | LangGraph | Run rival research in parallel, merge results and resume after human decisions. |
| Language model | Configurable chat model with tool calling and structured output | Compare evidence quality, latency and cost on the same fixtures before choosing a provider. |
| Discovery and news | Tavily, Context.dev and Exa | Compare candidates across providers and retain sources when one provider fails. Confirm the Context provider during integration. |
| Page reading | HTTPX and Beautiful Soup | Fetch public HTML and extract passages for claim-level citations. |
| Report visualizations | Pandas, Plotly and Kaleido | Prepare comparable observations, render interactive figures and export static images from the same data. See the [visualization strategy](report_visualizations.md). |
| Data contracts | Pydantic | Validate agent inputs, outputs and review decisions before updating state. |
| Persistence | LangGraph SQLite checkpointer and separate SQLite report table | Resume temporary work while retaining approved briefs independently. |
| Testing | pytest and mocked HTTP | Replay provider failures, approval decisions and conflicting evidence offline. |
| Observability and evaluation | LangSmith | Compare versions on approved fixtures and inspect redacted traces with consent. Live tracing defaults to off. |
| Version control | Git and GitHub | Track code, prompts, documentation and tested milestones together. |

## Agent communication and delegation

Each graph node receives the fields it needs and returns a typed update. LangGraph merges updates into the current run. Agents do not share a conversation transcript or call each other directly.

| Handoff | Data exchanged | Routing decision |
| --- | --- | --- |
| Orchestrator → Discovery | `RunSpec` with public scope, query plan and limits | Search within the authorized scope and return ranked `Candidate` records with reasons. |
| Discovery → graph → Collector | Selected domains and the evidence behind each match | Pause for uncertain matches. Dispatch one Collector task per confirmed domain. |
| Collector → Analyst | One domain’s `Evidence[]`, including source IDs, passages, dates and gaps | Extract one `Profile` with claims linked to those source IDs. |
| Analyst → validator → Orchestrator | Profiles, conflicts and missing evidence by domain | Retry only the affected domain once within budget, then assemble the comparison with unresolved gaps visible. |
| Orchestrator → reviewer → graph | `Draft` and a `Decision` tied to its run and digest | Revise, reject or save the exact approved version. A changed draft needs fresh approval. |

For example, if the pricing page for the second rival times out, the other two branches can finish. The graph stores their results by domain, retries the missing lookup within budget and presents the profiles in shortlist order. A late result for a replaced rival must be discarded before synthesis.

## Control flow

```mermaid
flowchart TD
  A[Streamlit scope and consent] --> B[Orchestrator validates request]
  B --> C[Discovery ranks candidates]
  C --> D{Three clear matches?}
  D -->|No| E[Interrupt for user selection]
  E -->|Change scope| A
  E -->|Confirm| F[Dispatch one branch per rival]
  D -->|Yes| F
  F --> G[Collector searches and reads pages]
  G --> H[Analyst extracts cited claims]
  H --> I[Join by competitor and validate]
  I -->|One targeted retry if budget allows| G
  I --> J[Orchestrator drafts comparison and implications]
  J --> K[Interrupt for review]
  K -->|Replace competitor| F
  K -->|Revise| J
  K -->|Reject| L[End without report]
  K -->|Approve version| M[Commit approved brief and offer download]
```

Every interrupt also permits cancellation. Replacing a rival discards that branch's dependent claims and regenerates the synthesis. Retain unaffected evidence. A user may accept two verified rivals as a labeled partial deliverable, which fails the full completion metric. With fewer than two, request a narrower scope or stop.

## Why four roles

| Role | Owns | Returns |
| --- | --- | --- |
| Orchestrator | Plans queries from scope, routes work through the graph, synthesizes validated evidence and audience implications | Research plan, comparison draft and questions for review |
| 1 · Discovery | Searches for alternatives, resolves domains, excludes the target, aliases, directories and unrelated products | Ranked candidates, reasons, sources and uncertainty |
| 2 · Collector | Runs web and news searches per rival, prioritizes official product and pricing pages, deduplicates syndicated news | Evidence bundles with dates and coverage gaps |
| 3 · Analyst | Extracts structured claims from one bundle, distinguishes observations from inference and identifies conflicts | Competitor profile and requests for missing evidence |

Use LangChain agents with scoped tool access for discovery and collection, and structured model responses for analysis and synthesis. LangGraph owns transitions, budgets and permissions. A free-form supervisor makes replay and cost bounds harder to test. A fixed linear chain makes selective retries and approval resumes cumbersome.

Do not add a fifth agent for formatting, audience selection or citation checks. Templates and validators can handle those tasks deterministically. If a human audit finds repeated plausible but unsupported claims, evaluate an independent evidence reviewer against the same failures and measure added time and cost before adopting it.

## Selection and evidence rules

1. Resolve the target product and buyer. If the domain maps to several products, ask which one. Query all three configured providers in the full discovery mode. Support single-provider development with a visible coverage warning.
2. Score verified candidates for product substitution (0–4), buyer overlap (0–3), geographic fit (0–2) and corroboration by an independent source (0–1). Record evidence per dimension. Require substitution ≥3, total ≥7 and an identifiable official domain. Ask if fewer than three qualify or third and fourth tie. Scores describe fit, not market leadership.
3. Prefer first-party evidence for prices and capabilities. Keep currency, region, tier, unit and billing interval together. Distinguish contact-sales pricing from an inaccessible page. Show conflicting prices with dates and sources. Never treat missing evidence as an absent feature.
4. Record publication and retrieval dates separately. Only dated items in the requested window count as recent news. Show “No verified news found in this window” if necessary. A provider returning the same URL twice counts once.
5. Require claim-level links to supporting passages. Reject unknown source IDs, wrong domains for official claims and invalid dates. Human review checks semantic support. Label interpretations and link them to underlying facts.

## Data flow and memory

```text
Query or form → PlanDraft → confirmed RunSpec → queue → Candidate[] → selected domains
  → Evidence[] per domain → Profile[] → validated comparison
  → Draft(version, digest) → Decision(run, digest) → ApprovedBrief → selected Markdown or HTML artifacts
```

| Record | Essential fields | Lifetime and location |
| --- | --- | --- |
| Form | Unsubmitted scope, UI selection | Streamlit session only, cleared on reset or disconnect |
| RunSpec / graph state | Random thread ID, scope, provider permissions, baseline ID, limits, usage, branch status, errors, revision and decision | Local SQLite checkpointer after consent, expires 24 hours after start |
| Evidence | Source ID, domain, URL, title, provider, short excerpt, published and fetched timestamps | Same checkpoint lifetime, raw HTML discarded after parsing |
| Profile | Name, selection rationale, pricing, features, positioning, dated news, gaps and conflicts, each claim with source IDs | Per-domain keyed state merged in stable rank order |
| ApprovedBrief | Run ID, version digest, scope, reviewed files, artifact digests, linked evidence and approval timestamp | Separate local SQLite table until confirmed deletion, unique by run and digest |

Check expiry on startup, before resume and during periodic cleanup while running. Refuse expired resumes immediately and purge on next cleanup if offline. No global conversation memory. Only a selected prior report enters a new run. Keep private notes local and send only reviewed public scope and necessary public passages to configured services.

Use [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence) and [interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) with the same thread ID on resume. Keep side effects outside interrupt nodes because execution restarts at the node boundary. Compare the approval digest to the rendered bytes before committing. Duplicate resumes return the existing artifact. A failed save can retry without running research again.

## Five tools and limits

| Tool | Access | Boundary |
| --- | --- | --- |
| [Tavily Search](https://docs.tavily.com/documentation/api-reference/endpoint/search) | Read | Web and news queries |
| [Context Search](https://www.context.dev/search-api) | Read | Proposed Context.dev provider for company discovery and corroboration, verify credentials and schema during integration |
| [Exa Search](https://exa.ai/docs/reference/search) | Read | Alternative products and supporting pages |
| read_public_page | Read | HTTPX and Beautiful Soup for public HTML, enforce HTTPS, public addresses and redirect checks, timeout and size limits |
| save_and_export | Write | Graph-only action after explicit approval, persist and render one reviewed version |

Start with three concurrent rival branches, 15 search calls, 18 page reads, 12 model calls and a 10-minute research deadline per run. Count retries against shared limits, reserve synthesis capacity and cap model tokens per call. Display estimated usage before consent. No paid calls without explicit budget authorization, no automatic top-ups. Retry timeouts, rate limits and temporary server failures once with bounded backoff. Skip unauthorized providers, surface degraded coverage and stop if none work. Treat retrieved text as untrusted data. Never expose credentials or grant page content control of tools.

## Proposed implementation layout

Streamlit and [Jupyter notebooks](notebooks.md) import the same research service. Keep the graph independent of the UI so a future CLI can reuse it. Notebook dependencies are optional.

```text
week3/
  README.md
  docs/                       architecture, release, handoff and build journal
  pyproject.toml, uv.lock     dependencies and reproducible environment
  .env.example                names only
  app.py                      Streamlit entry
  src/market_research/
    config.py, schemas.py     provider settings and typed contracts
    intake.py, worker.py      draft reconciliation and queued execution
    graph.py, state.py        routing, parallel branches, reducers and interrupts
    agents/                   orchestrator, discovery, collector, analyst
    tools/                    three adapters, page reader and approved export
    prompts/                  versioned role instructions
    evidence.py               claim validation and source resolution
    visualizations/           price, feature, timeline and audience charts, themes and validation
    reports/                  Phase 4 migration of reports.py to Markdown and HTML renderers
    storage.py                checkpoints, expiry and approved reports
    ui/                       scope, progress, review and download views
  notebooks/                  phased experiments against the shared service
  tests/fixtures/             synthetic provider responses and failure cases
  evals/                      datasets, rubrics, runners and results
  examples/                   reviewed public sample and source manifest
  storage/                    ignored local databases
```

A local process keeps the first demo small. Before shared hosting, add authentication, tenant-specific access checks, managed persistence and a distributed queue. A public source repository does not imply public access to user reports.
