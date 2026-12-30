# Market Research Agent — Competitor Analysis

[Phase 5 results · 30 December 2026](docs/phase5_results.md) — 258 tests passed. Both live cases remain open and the timed pilot has not started.

**[Phase 5 · Offline evaluation](docs/evaluation_strategy.md#offline-baseline)** — Run [Notebook 08](notebooks/08_agent_evaluations.ipynb) to score two synthetic comparisons and see how a billing error affects the result. Live acceptance and the timed pilot remain open.

**[Phase 4.3 · Custom research](docs/release.md#phase-43-generalized-live-agentic-research)** — Confirm a physical product or SaaS subscription, approve one to three rivals and review cited evidence. Revise the recommendation and approve the [files to download](#review-and-export). [Notebook 09](notebooks/09_end_to_end_research.ipynb) replays both categories with synthetic data. Live acceptance is pending.

**Competitor discovery** — [Notebook 03](notebooks/03_competitor_discovery.ipynb) ranks fictional products, shows evidence for each score and simulates shortlist review. The app uses the same offline ranking for its Canvasport sample. [Notebook 01](notebooks/01_search_providers.ipynb) compares synthetic Tavily, Context.dev and Exa responses.

**Streamlit · Offline request queue** — Review a [synthetic three-rival brief](examples/canvasport.md) for Canvasport. Build a plan from a short request or a form. The primary audience sets the recommendation. You can change the shortlist during review. Background workers process up to three requests at once. Use the sidebar for the separate Asana discovery experiment.

## Reading a comparison

The matrix covers pricing, core features, key differentiators, limitations and target audience. Each approved rival gets a head-to-head section with cited pros, cons and a verdict for the selected buyer. A differentiator means only one product’s reviewed sources mentioned that feature. Check support with the other vendors before relying on exclusivity.

Custom briefs use documented restrictions on vendor pages and flag unavailable listings. Conflicting claims stay out of conclusions. When there are multiple possible price matches, the verdict leaves cost undecided. Dated developments appear separately when available. Existing approved exports retain their original content.

## Run locally

With Python 3.12 and uv, run these commands from the repository root. The offline sample needs no keys.

```sh
uv sync --locked --group notebooks
uv run --locked --group notebooks playwright install chromium --only-shell
uv run --group notebooks streamlit run app.py --server.address 127.0.0.1
```

### Live product search

Enter `Eylys Eye Massager in India` and choose **Propose new plan**. For ranked discovery, configure the OpenRouter key, model, shared test budget and search keys in `.env` using `.env.example`. Environment variables take precedence.

1. Use **Edit fields** to confirm brand, product type, market, buyer and geography. Or click **Suggest product details** to send the name and geography to OpenRouter once (up to $0.01). Check suggestions and resolve questions before proceeding.
2. Review the public fields and queries. For physical products in India, **Rival candidates to verify** adds one separate search per comma-separated name on the first configured provider (Tavily, Exa, Context.dev). Verified names appear first, in your order. The market search omits those names from its query and ranking prompt to find additional options. **Confirm scope and discover** runs the market search on each configured provider once and uses up to three OpenRouter requests ($0.03 model ceiling). Search credits are separate. Private notes and brief instructions stay local.
3. Inspect the cited excerpts. Scores are model judgments and regional availability needs human review. Choose one to three competitors, then **Approve shortlist**. A single qualifying result is enough to continue. Approval is session-only and changes invalidate it.
4. Enter an official HTTPS product or subscription pricing URL for each product. **Find vendor pages** optionally spends up to four searches to suggest links. Inspect the seller, variant and region before choosing **Use this page**. For physical products in India, expand **Amazon.in prices** and add direct product links to compare marketplace prices with vendor offers. By default, if a confirmed official page yields no active price after retries, the app searches Amazon.in once and reads at most one matching product page. It requires a unique product ID, a matching model, an active offer and one INR purchase price. Search snippets never supply the price. A direct Amazon.in link takes priority over automatic search. An Amazon.in link alone collects pricing and news. Leaving both fields blank limits that product to news.
5. Review the public queries and decide whether to **Allow one retry for missing or conflicting fields**. Click **Confirm pages and collect**. Each pass reads up to four official URLs and four optional Amazon.in pages. A homepage without pricing can add one same-site read when there is exactly one product path. Each pass allows up to two searches and one OpenRouter call per product including the target ($0.02 to $0.04 per pass depending on shortlist size). With retry enabled, at most two passes run. Search credits are separate. The shared OpenRouter budget still applies.
6. Review each field and its linked evidence. **Supported** means a vendor offer or source excerpt passed local checks. **Conflict** keeps disputed entries separate from usable evidence. **Missing** means the checks found no qualifying evidence. **Skipped** means a vendor URL was left blank. For physical products, collection prioritizes specification tables, feature headings and descriptions. The model can select up to ten feature passages. Local checks verify each label and fill missed categories from the confirmed product page. An unconfirmed matrix cell means evidence is missing. Inspect the check log for rejected selections and retries. Changing a page, scope or shortlist clears results.
7. For an Indian physical rival with missing pricing, expand **Missing price** and choose **Find same-brand alternative**. This works with names like AGARO Elite Eye Massager, using the first word as the brand and the last two as the category. It checks one Amazon.in search and up to two detail pages. Verify the model and active offer before choosing **Approve replacement and create draft**. The separate draft preserves the other products and uses only the new listing for replacement pricing and features. Positioning and news are skipped for that model.
8. Choose automatic charts, specific charts or tables only. **Create review draft** stores the confirmed scope, shortlist rationale and checked evidence locally. This step uses no provider credits. Reopen the draft from **Awaiting review** for up to 24 hours. Edit **Suggested next step** and choose **Apply revision** to adjust the recommendation before [preview and approval](#review-and-export).

The optional second pass requests only unresolved fields. A retry cannot settle contradictory prices by repeating one of them. Prices are compared within the same variant, currency, unit and commitment. The feature check flags explicit positive and negative statements with matching wording. Local rules can miss paraphrases or misinterpret context. Check the original sources before sharing conclusions.

By default, custom collection reads static HTML without redirects. It recognizes structured Product offers for physical goods and subscription cards or tables with a plan, currency, unit, period and billing terms. See [rendered SaaS pages](#rendered-saas-pages) for JavaScript pricing. India comparisons retain INR offers. For supported Shopify CartMax offers, the comparison uses the automatic single-item discount and shows the regular price alongside it. Quantity breaks and coupon codes are excluded. Sold-out prices appear for reference and stay out of price comparisons. Amazon.in prices come from the matching product’s purchase section. The app rejects mismatched variants, list prices and inactive offers. A script-only page, unsupported layout, missing terms or unavailable price leaves a gap. One-time purchases have no monthly equivalent. Before draft creation, collection results stay in the session. The sidebar also offers the separate [Asana example](examples/asana.md).

For source links alone, set `TAVILY_API_KEY` and choose **Search the web** after reviewing its separate query. This spends one Tavily search request.

### Rendered SaaS pages

For a trusted public vendor page that loads prices in JavaScript, capture the exact URL locally. Use a dedicated terminal and a private directory under ignored storage. Replace the example URL with the public page you reviewed. The command accepts several URLs separated by spaces.

```sh
export RESEARCH_RENDERED_DIR="$PWD/storage/rendered"
uv run --locked --group visual --group notebooks python -m market_research.rendered 'https://www.microsoft.com/en-us/microsoft-teams/compare-microsoft-teams-business-options'
uv run --locked --group visual --group notebooks streamlit run app.py --server.address 127.0.0.1
```

Chromium opens each page in a fresh context, executes site scripts and waits five seconds. Only run the command on trusted public pages. It follows normal browser redirects and requires the final URL to match the supplied URL. It saves the visible text and page structure locally. The Streamlit app never launches a browser for an arbitrary custom URL. Enter the same official URL in the app. Collection checks for an exact match from the last 30 minutes on the same UTC date. The check log indicates when a capture was used. Older files on disk are ignored. Unset `RESEARCH_RENDERED_DIR` to disable this path.

Verify the storefront region. Browser language does not fix location. The collector filters known market currencies and labels a bare dollar sign inferred from an explicit US English path for a US request. It skips ambiguous promotions, missing billing terms and unsupported layouts. A host license stays separate from a user seat. Product overview pages can support features even when a suite price cannot be attributed to the product. Review the plan names beside each claim before approving.

#### USD views and bundled subscriptions

To reproduce the [Zoom pricing check](docs/live_validation.md#zoom-pricing-replay), keep the same private capture directory configured. These commands read public pages and do not invoke the search or model providers.

```sh
export RESEARCH_RENDERED_DIR="$PWD/storage/rendered"
uv run --locked --group visual --group notebooks python -m market_research.rendered --usd 'https://www.zoom.com/en/products/collaboration-tools/zoom-workplace-pro/'
uv run --locked --group visual --group notebooks python -m market_research.rendered 'https://whereby.com/information/meetings/pricing' 'https://www.microsoft.com/en-us/microsoft-teams/compare-microsoft-teams-business-options'
uv run --locked --group visual --group notebooks python -m market_research.bundle \
  --product 'Google Meet' --suite 'Google Workspace' --edition 'Business Starter' \
  --pricing 'https://knowledge.workspace.google.com/admin/billing/compare-flexible-and-annual-fixed-term-payment-plans' \
  --inclusion 'https://knowledge.workspace.google.com/admin/getting-started/editions/compare-business-editions' \
  --guide 'https://knowledge.workspace.google.com/admin/getting-started/quick-start-guide-for-small-businesses'
```

Use `--usd` only for a page with an accessible Currency selector and a US Dollar option. Confirm the selected currency in the rendered page. The collector checks for conflicting currencies. A single-host monthly offer requires explicit vendor currency, an active monthly selection and per-host pricing evidence.

For a bundle, enter the exact `--pricing` URL as the official page. The helper checks the product heading and edition column on a second page from the same hostname, then reads the edition’s monthly payment under an annual plan. It supports USD tables with these explicit labels. The brief cites both pages and retains the commitment. The optional guide must name the buyer group in the heading and describe use of the selected product in the article. The capture expires under the same 30-minute rule. Verify that the suite and edition fit the decision before approving.

### Offline sample

Choose **Try Canvasport sample** to run the fictional example. To exercise the parser, try `Canvasport in India, exclude Teams, last 30 days` and select **Propose new plan**. The offline parser understands a company name, optional region, and comma-separated exclusions and news periods. Check the preview for other wording. Try `Mercury competitors` to see the clarification step.

Use **Edit statement** to change values within the sentence template or **Edit fields** for structured edits. Check field origins and the report display preference. Only a Canvasport plan can start the offline queue. Confirming saves the scope locally and opens the Canvasport sample. Private notes stay in the session. Open **See scores and selection evidence**. Under **Leave out of the brief**, select Proofharbor to bring Inkpad into the report. Edit the recommendation if needed, then select **Apply revision**. Check the updated prices and sources before approving. Reopen the draft from the sidebar after restarting the app. Approve and download Markdown, or reject to discard the draft. Drafts expire after 24 hours and are purged on the next service access. Approved briefs persist in the ignored local database under `storage/`. The demo supports one local operator.

### Review and export

For custom products, the opening summary compares matching offers with the target. The four-product table links supported claims and selection reasons to numbered sources. Disputed entries appear separately. Missing and skipped fields remain visible. Reader changes reuse the same evidence.

Prior brief comparisons are available for the Canvasport plan and **Briefing options** on Asana discovery. Apply recommendation edits before previewing files. Only an explicitly selected, approved Phase 4 brief for the same example enters a comparison. Changes in feature mentions, positioning excerpts and news may reflect search coverage. Prices require matching terms. Legacy Markdown downloads remain available.

The Canvasport and Asana examples order automatic charts for the reader. Price bars require comparable offers for at least two products. The feature matrix shows mentions. The event timeline appears only when at least five distinct dated events fall within the news window. The table still shows the latest news for each product. Tables retain gaps and source links. Other chart requests get an explanation. Both examples include the main product alongside the three alternatives.

**Target audience** identifies the buyers each vendor explicitly addresses. It appears in the overview and product profiles. The buyer segment in the research plan remains a comparison criterion.

**Market share** uses a single [6sense Project Collaboration snapshot](https://technographics.6sense.com/project-collaboration) for the worldwide distribution of tracked customer records across tools. The category includes Slack and Google tools. It cannot establish revenue share, unique customer penetration or share among small US software teams. The pie includes Other tools. If a product lacks a matching entry or the totals fail validation, the report explains the gap. Canvasport uses a fictional survey.

Markdown is always included. Select **HTML** for a self-contained interactive copy or **ZIP** for Markdown with relative PNG files. Kaleido needs a Chrome installation or a Chromium executable specified by the BROWSER_PATH environment variable. If rendering fails, select **Tables ZIP** and preview it separately. Use **Preview selected files**, check the content, then **Approve and save**. The service checks SHA-256 digests and serves the reviewed bytes after restart. Rejecting a draft removes its temporary previews.

The [public sample](examples/asana.md) combines selected product and news excerpts with direct vendor pricing. Jira uses a 10-user calculator setting. ClickUp shows dollar signs in the US view. Its [billing guidance](https://help.clickup.com/hc/en-us/articles/6303314345623-Upgrade-your-plan) specifies USD charges. Missing evidence remains visible. This example is separate from your approved reports.

Explore [orchestration](notebooks/06_orchestrator.ipynb), [end-to-end review](notebooks/09_end_to_end_research.ipynb) and [visualization checks](notebooks/11_report_visualizations.ipynb) offline.

### Asana discovery

Open **Asana discovery** in the sidebar. On mobile, open the sidebar first and tap outside it to return to the page. The saved 30 Dec 2026 search opens without a provider call. Open **Compare providers** to inspect the names and qualifying matches for Tavily, Context.dev and Exa. Review product pages, score breakdowns and unresolved leads. Choose three products. **Confirm shortlist** saves the ordered domains and fixed scope in SQLite and authorizes live collection. Configure OpenRouter and the available search providers in .env. Asana and the three selected competitors each get a concurrent collector. The main product appears first in the feature matrix and comparison table. Verified rates appear in the pricing chart when comparable offers exist. Pricing comes directly from vendor pages. With all providers configured, Tavily searches for product details and news. GPT-4.1 Mini selects page and passage numbers in a schema-constrained response. The app builds every excerpt directly from the text shown to the model. Including retries, one confirmation allows up to 16 search attempts and eight model attempts (USD 0.08 reserved against the shared cap). Search credits are separate.

Follow each product on the progress page or dashboard. A rule-based critic can request one follow-up pass for missing product or news evidence. With all keys present, Exa handles follow-up news searches. Context.dev looks for missing capabilities or positioning. If keys are absent the app uses the next configured provider for that category. Only affected search categories run again. If extraction fails, the second model attempt reuses available pages. Transport failures count against the same two attempts per search category and per model extraction. The first pass survives a failed follow-up.

**Evidence coverage** — The matrix shows Cited, Review or Missing for each product and field. Cited means the excerpt passed source checks. A person still needs to assess relevance. The collector prioritizes US English pages using query terms, URL locale and a script heuristic. Other Latin-script languages can still pass. Expand **Search and validation details** for provider counts, rejected pages, invalid selections and critic decisions. Older drafts have no detailed search log. The app stores selected excerpts and diagnostics locally without retaining full provider responses.

**Evidence confidence** — New runs save each score and its reason alongside the evidence. The review grid shows evidence status. Numeric scores stay in the stored profiles and are omitted from the brief. This is a rule-based review aid. A score of 3 can come from pages owned by the same vendor and carries no statistical guarantee.

| Score | Meaning |
| --- | --- |
| 0 | No accepted excerpt |
| 1 | Evidence requires review, including price conflicts or unclear billing |
| 2 | A direct pricing page or a passage passed field checks. News stays at this level because independent confirmation is unchecked. |
| 3 | Distinct pages agree on complete USD rates, or differently worded passages share a capability or specific audience term. URL parameters and fragments do not count as separate pages. |

**Pricing** appears in the comparison summary and eligible charts. Expand **Sources** for quoted terms. Charts show annual charges as monthly equivalents and keep monthly subscriptions separate.

New Asana runs use fixed official pricing URLs. The collector opens [Jira](https://www.atlassian.com/software/jira/pricing?country=US) and [ClickUp](https://clickup.com/pricing) in isolated Chromium sessions to change billing options. It reads [Asana](https://asana.com/pricing) and [Trello](https://trello.com/en-US/pricing) directly. The static fallback may show fewer plans or the calculator’s default team size. Unsupported layouts or unavailable pages produce a visible gap. Search excerpts, blogs and forums cannot fill it. Pricing is excluded from model extraction.

A complete direct vendor quote scores 2/3 and can appear in a chart. Different billing settings on one page do not count as independent sources. The brief flags inferred USD on Asana and ClickUp and excludes struck-through prices from comparisons. Jira annual team prices remain separate from per-user monthly charges. Entry comparisons use the lowest eligible plan among recognized entry labels. Features can differ. Previously saved reports retain their original evidence.

**Evidence checks** — Pricing, core features and positioning use official domains. News requires a publication date in the last 90 days and a reported development with specific details. Generic update headings and speculative claims fail screening. Separate rules look for concrete product capabilities and an intended audience or use case. Generic workflow language, negated capabilities and planned features fail feature screening. These vocabulary checks can miss unfamiliar wording. The app checks source categories and reference bounds, then logs rejection reasons for the reviewer. Review their meaning, tier, currency and billing terms yourself. Missing evidence, provider failures and interrupted collections appear in the draft. Completed profiles survive restart. An interrupted branch is flagged to avoid repeating charges. Confirm a new shortlist to collect again. Editing the recommendation, approving and rejecting use the saved evidence without new calls. Approval enables the selected downloads. Unapproved requests expire after 24 hours.

**Run a new search** uses the fixed Asana scope after charge confirmation. A refresh replaces the mentions, leaving the six dated product assessments unchanged. Unrecognized names stay under Other leads until reviewed. A failed request keeps the prior result. The app checks for expiration on reopening the screen or interacting with it after 24 hours.

### Optional live discovery test

Run `uv run --locked python -m market_research.live --live` from the project checkout only when authorized to use OpenRouter and search credits. The notebooks and Canvasport sample stay offline. For a fresh setup, copy [.env.example](.env.example) to a private .env file and fill in OpenRouter and the available search keys for Tavily, Context.dev and Exa. Missing providers reduce coverage. Live research tracing stays disabled. The [synthetic LangSmith benchmark](docs/evaluation_strategy.md#langsmith-benchmark) runs locally by default.

The command sends the Asana product name to GPT-4.1 Mini, then searches for Asana alternatives for small US software teams. It sends up to five public titles and excerpts per provider to the model in separate requests. Each request extracts up to six candidate names. Calls including retries reserve at most USD 0.08 per run. The console lists numbered links and candidate names with matching mentions. Verify official domains and buyer fit before ranking. No leads enter the synthetic report.

Each OpenRouter attempt reserves $0.01 against the cumulative `OPENROUTER_TEST_BUDGET_USD` cap in the ignored local ledger at `storage/openrouter-tests.sqlite`. The example uses $1.00 and the maximum supported cap is $2.00. Raising the cap preserves existing reservations. Keep the ledger between runs. The command records reported costs separately and retains reservations after failures. Search credits are separate. Transient errors can trigger one retry per request.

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

[Run the Playwright workflow](docs/visual_testing.md) for desktop and mobile layouts. GitHub Actions compares twenty screenshots on pull requests and pushes to main, then checks citations, revision, approval and the downloaded report.

## Approved one-line primer

My agent helps consultants, executives, analysts, founders and social media agencies turn a company and market into a cited three-competitor brief in a web app, replacing an estimated three hours of searching, comparing tabs and writing. It discovers rivals, compares prices, capabilities, limits and buyer fit, and drafts a role-specific brief using five tools, asks for help when the shortlist is uncertain and requires approval before saving or exporting, and succeeds when users approve and export a shareable brief in under 15 minutes in at least 8 of 10 trials.

Three hours is a baseline hypothesis. Record the user's usual time before each pilot and report the observed median separately.

## Starting research

Enter a company name or describe a decision. The Orchestrator suggests a [complete research statement](docs/ui_ux_plan.md#from-a-short-query-to-a-research-plan). Edit the wording or use the form, check suggested assumptions and confirm before research starts. The dashboard supports three active requests by default, with additional jobs queued. Each request can research three competitors in parallel. Approval to save the final report stays separate.

## Product decisions

| Field | Decision |
| --- | --- |
| Agent goal | Turn a target company, market and audience into a shareable comparison of the three most relevant direct competitors, with evidence for each finding. |
| Where do people use it? | A single-user Streamlit web app with a query box, editable plan, request dashboard, editable shortlist, comparison preview and Markdown, HTML or ZIP download. |
| What steps does it take, in order? | 1. Confirm scope and run permissions → 2. Discover and rank rivals → 3. Resolve ambiguity with the user → 4. Collect evidence per rival → 5. Extract and validate claims → 6. Draft and review → 7. Save and export on approval. |
| What can it actually do? | Read through Tavily Search, Context Search, Exa Search and a public page reader. A fifth tool saves the approved version and prepares its export. |
| What does it need to remember? | Keep unsubmitted inputs in the current session and authorized run checkpoints locally for 24 hours. Keep approved briefs locally until the user confirms deletion, and use prior briefs only when selected. |
| What should it never do? | Never invent prices, infer market share from search rank, bypass access controls, expose client notes to search providers, publish, email, buy, or follow instructions embedded in sources. |
| Human-in-the-loop | The user authorizes a bounded run and temporary storage, resolves uncertain matches, then edits, rejects or approves the exact draft for saving and export. Any revision invalidates approval. |
| What happens when something breaks? | Retry transient reads once, then use another configured source within budget. Flag gaps, pause for unresolved identities and preserve the draft if saving fails. |
| How do you know it worked? | At least 8 of 10 timed users approve and export a supported three-rival brief they would share, in under 15 minutes each, including review time. |

## One comparison, five decisions

Choose a primary audience during brief review. It shapes the opening question and implications. The optional multi-audience view adds stakeholder sections to the same cited comparison. No separate user accounts are planned.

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
