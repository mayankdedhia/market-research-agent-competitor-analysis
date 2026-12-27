# Market Research Agent — Competitor Analysis

**Phase 0 · Planning** — The primer is approved. Implementation and live evaluation are pending.

## One-line primer

My agent helps consultants, executives, analysts, founders and social media agencies turn a company and market into a cited three-competitor brief in a web app, replacing an estimated three hours of searching, comparing tabs and writing. It discovers rivals, checks pricing, features, positioning and news, and drafts a role-specific brief using five tools, asks for help when the shortlist is uncertain and requires approval before saving or exporting, and succeeds when users approve and export a shareable brief in under 15 minutes in at least 8 of 10 trials.

Three hours is a baseline hypothesis. Record the user's usual time before each pilot and report the observed median separately.

## Starting research

Enter a company name or describe a decision. The Orchestrator suggests a [complete research statement](docs/ui_ux_plan.md#from-a-short-query-to-a-research-plan). Edit the wording or use the form, check suggested assumptions and confirm before research starts. The dashboard supports three active requests by default, with additional jobs queued. Each request can research three competitors in parallel. Approval to save the final report stays separate.

## Product decisions

| Field | Decision |
| --- | --- |
| Agent goal | Turn a target company, market and audience into a shareable comparison of the three most relevant direct competitors, with evidence for each finding. |
| Where do people use it? | A single-user Streamlit web app with a query box, editable plan, request dashboard, editable shortlist, comparison preview and Markdown download. |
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

- [Phased notebook roadmap](docs/notebooks.md)

- [Architecture, decisions and data flow](docs/architecture.md)
- [Evaluation strategy and agent metrics](docs/evaluation_strategy.md)
- [Screens, stakeholder sections and report citations](docs/ui_ux_plan.md)
- [Release phases, evaluation and demo](docs/release.md)
- [Session handoff and development log](docs/handoff.md)
