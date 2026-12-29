# Market Research Agent — Competitor Analysis

**Phase 2 in progress · Competitor discovery** — [Notebook 03](notebooks/03_competitor_discovery.ipynb) ranks fictional products, shows evidence for each score and simulates shortlist review. The app uses the same offline ranking for its Canvasport sample. [Notebook 01](notebooks/01_search_providers.ipynb) compares synthetic Tavily, Context.dev and Exa responses.

**Streamlit · Offline request queue** — Review a [synthetic three-rival brief](examples/canvasport.md) for Canvasport. Build a plan from a short request or a form. The primary audience sets the recommendation. You can change the shortlist during review. Background workers process up to three requests at once. Use the sidebar for the separate Asana discovery experiment.

## Run locally

With Python 3.12 and uv, run these commands from the repository root. No API keys are needed.

```sh
uv sync --locked --group notebooks
uv run --group notebooks streamlit run app.py --server.address 127.0.0.1
```

Try `Slack in India for founders, exclude Teams, last 30 days` and select **Propose new plan**. The offline parser understands a company name, optional region and reader, and comma-separated exclusions and news periods. Check the preview for other wording. Try `Mercury competitors` to see the clarification step.

Use **Edit statement** to change values within the sentence template or **Edit fields** for structured edits. Check field origins and the report display preference. Confirming saves the scope locally and opens the Canvasport sample. Private notes stay in the session. Open **See scores and selection evidence**. Under **Leave out of the brief**, select Proofharbor to bring Inkpad into the report. Edit the recommendation if needed, then select **Apply revision**. Check the updated prices and sources before approving. Reopen the draft from the sidebar after restarting the app. Approve and download Markdown, or reject to discard the draft. Drafts expire after 24 hours and are purged on the next service access. Approved briefs persist in the ignored local database under `storage/`. The demo supports one local operator.

### Asana discovery

Open **Asana discovery** in the sidebar. On mobile, open the sidebar first and tap outside it to return to the page. The saved 30 Dec 2026 search opens without a provider call. Open **Compare providers** to inspect the names and qualifying matches for Tavily, Context.dev and Exa. Review product pages, score breakdowns and unresolved leads. Choose three products and confirm. Editing a selection invalidates confirmation. The shortlist stays in this session and has no report export.

**Run a new search** uses the fixed Asana scope after charge confirmation. A refresh replaces the mentions, leaving the six dated product assessments unchanged. Unrecognized names stay under Other leads until reviewed. A failed request keeps the prior result. The app checks for expiration on reopening the screen or interacting with it after 24 hours.

### Optional live discovery test

Run `uv run --locked python -m market_research.live --live` from the project checkout only when authorized to use OpenRouter and search credits. The notebooks and Canvasport sample stay offline. For a fresh setup, copy [.env.example](.env.example) to a private .env file and fill in OpenRouter and the available search keys for Tavily, Context.dev and Exa. Missing providers reduce coverage. LangSmith is unused.

The command sends Asana and the Executive audience to GPT-4.1 Mini, then searches for Asana alternatives for small US software teams. It sends up to five public titles and excerpts per provider to the model in separate requests. Each request extracts up to six candidate names. Calls including retries reserve at most USD 0.08 per run. The console lists numbered links and candidate names with matching mentions. Verify official domains and buyer fit before ranking. No leads enter the synthetic report.

Each OpenRouter attempt reserves $0.01 against a maximum cumulative $1 in the ignored local ledger at `storage/openrouter-tests.sqlite`. Keep the ledger between runs. The command records reported costs separately and retains reservations after failures. Search credits are separate. Transient errors can trigger one retry per request.

### Request dashboard

Open **Dashboard** in the sidebar to inspect requests, cancel unfinished work or resume a review. The sample usually finishes before you see a queue. [Notebook 10](notebooks/10_parallel_research.ipynb) holds three slots to demonstrate a fourth request waiting. Set `RESEARCH_SLOTS` to a positive integer before starting Streamlit to change the default of three.

Workers run inside the local Streamlit process. Reopening the app resumes queued work and reclaims abandoned leases after 30 seconds. Reviews release their slots. The 10-minute active time limit excludes time in the queue and review. Cancelling removes the scope and checkpoint. The dashboard retains the cancelled request ID and timing until expiry. The sample makes no paid calls.

### Notebook and tests

Open [02 · Research intake](notebooks/02_research_intake.ipynb) to compare the two entry paths. Open [07 · Human review](notebooks/07_human_in_the_loop.ipynb) with the project kernel. It simulates decisions on fictional records in a temporary database. To run just the app without Jupyter, omit `--group notebooks` from the setup and app commands.

```sh
uv run --group notebooks jupyter lab notebooks
uv run --group notebooks pytest -q
uv run --group notebooks ruff check app.py src tests
```

### Automated visual testing

[Run the Playwright workflow](docs/visual_testing.md) for desktop and mobile layouts. GitHub Actions compares eighteen screenshots on pull requests and pushes to main, then checks citations, revision, approval and the downloaded report.

## Approved one-line primer

My agent helps consultants, executives, analysts, founders and social media agencies turn a company and market into a cited three-competitor brief in a web app, replacing an estimated three hours of searching, comparing tabs and writing. It discovers rivals, checks pricing, features, positioning and news, and drafts a role-specific brief using five tools, asks for help when the shortlist is uncertain and requires approval before saving or exporting, and succeeds when users approve and export a shareable brief in under 15 minutes in at least 8 of 10 trials.

Three hours is a baseline hypothesis. Record the user's usual time before each pilot and report the observed median separately.

## Starting research

Enter a company name or describe a decision. The Orchestrator suggests a [complete research statement](docs/ui_ux_plan.md#from-a-short-query-to-a-research-plan). Edit the wording or use the form, check suggested assumptions and confirm before research starts. The dashboard supports three active requests by default, with additional jobs queued. Each request can research three competitors in parallel. Approval to save the final report stays separate.

## Product decisions

| Field | Decision |
| --- | --- |
| Agent goal | Turn a target company, market and audience into a shareable comparison of the three most relevant direct competitors, with evidence for each finding. |
| Where do people use it? | A single-user Streamlit web app with a query box, editable plan, request dashboard, editable shortlist, comparison preview and Markdown or HTML download. |
| What steps does it take, in order? | 1. Confirm scope and run permissions → 2. Discover and rank rivals → 3. Resolve ambiguity with the user → 4. Collect evidence per rival → 5. Extract and validate claims → 6. Draft and review → 7. Save and export on approval. |
| What can it actually do? | Read through Tavily Search, Context Search, Exa Search and a public page reader. A fifth tool saves the approved version and prepares its export. |
| What does it need to remember? | Keep unsubmitted inputs in the current session and authorized run checkpoints locally for 24 hours. Keep approved briefs locally until the user confirms deletion, and use prior briefs only when selected. |
| What should it never do? | Never invent prices, infer market share from search rank, bypass access controls, expose client notes to search providers, publish, email, buy, or follow instructions embedded in sources. |
| Human-in-the-loop | The user authorizes a bounded run and temporary storage, resolves uncertain matches, then edits, rejects or approves the exact draft for saving and export. Any revision invalidates approval. |
| What happens when something breaks? | Retry transient reads once, then use another configured source within budget. Flag gaps, pause for unresolved identities and preserve the draft if saving fails. |
| How do you know it worked? | At least 8 of 10 timed users approve and export a supported three-rival brief they would share, in under 15 minutes each, including review time. |

## One comparison, five decisions

Choose a primary audience per brief. It shapes the opening question and implications. The optional multi-audience view adds stakeholder sections to the same cited comparison. No separate user accounts are planned.

| Reader | Question the brief answers | Tailored output |
| --- | --- | --- |
| Consultant | What can I defend in a client meeting? | Executive takeaway, evidence and questions for the client |
| Executive | Which recent change warrants action? | Dated developments, impact and a watchlist |
| Analyst | What changed since the last review? | Field-level differences against a selected approved brief, or a clearly marked first baseline |
| Founder | Where could we differentiate? | Buyer overlap, pricing trade-offs and a gap to test |
| Social media agency | Which message should we test to support sales? | Observed brand promises, a campaign hypothesis, CTA and conversion metric |

Monitoring starts with manual reruns. A changed page alone cannot establish when a competitor changed its offer. Campaign ideas are hypotheses, with no implied sales lift.

## Project guide

- [Report visualizations and export formats](docs/report_visualizations.md)
- [Phased notebook roadmap](docs/notebooks.md)

- [Architecture, decisions and data flow](docs/architecture.md)
- [Evaluation strategy and agent metrics](docs/evaluation_strategy.md)
- [Screens, stakeholder sections and report citations](docs/ui_ux_plan.md)
- [Release phases, evaluation and demo](docs/release.md)
- [Session handoff and development log](docs/handoff.md)
