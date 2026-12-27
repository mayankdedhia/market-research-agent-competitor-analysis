# Research workspace and briefing design

## Who reads the report?

One person operates the local Streamlit app. The **primary audience** is a choice for each brief. It determines the opening question, executive summary and first implications section. The app needs no stakeholder accounts, saved personas or role permissions for this release.

**Optional sections** — Let the author select additional stakeholder sections. Default to the primary audience alone. For example, a consultant preparing a client presentation could include an executive decision and an agency campaign test in the same document. Show the comparison and bibliography once. Reuse verified facts when changing audiences, regenerate only the affected prose and require approval of the new version.

| Audience | Section | What the reader can do |
| --- | --- | --- |
| Consultant | Client recommendation | Compare options, explain trade-offs and identify assumptions to verify with the client. |
| Executive | Decisions and watchlist | Prioritize a dated development, assess its impact and choose a signal to monitor. |
| Analyst | Changes since last review | Compare cited snapshots for matching products and periods. Mark the first report as a baseline if none was selected. |
| Founder | Differentiation opportunities | Identify buyer overlap, compare entry prices and select a hypothesis to test. |
| Social media agency | Messaging and sales experiment | Connect observed positioning to a proposed message, call to action and conversion metric. Label expected effects as hypotheses. |

## From a short query to a research plan

Start with a text box labeled **What would you like to research?** and a **Use a form** alternative. A company name alone is enough to propose a plan. Show the complete statement first so the user can accept useful suggestions without filling in every field.

**User input** — “Slack”

**Suggested research statement**

> Identify Slack’s three closest competitors in workplace messaging for business teams worldwide. Compare pricing, core features and positioning, and summarize verified news from the last 90 days. Prepare a cited brief for an executive deciding which competitive developments to monitor.

**You provided** — Slack.

**Suggested** — Workplace messaging, business teams, worldwide, executive audience, market monitoring, standard comparison fields and 90 days.

**Fixed for this release** — Three competitors and a cited report.

If the user changes the audience to founder and geography to India, update the statement immediately.

> Identify Slack’s three closest competitors in workplace messaging for business teams in India. Compare pricing, core features and positioning, and summarize verified news from the last 90 days. Prepare a cited brief for a founder deciding how to differentiate a new product.

### Report display preferences

Default to **Automatic**. Offer **Choose charts** and **Tables only** in the plan editor. Preview supported views and explain skipped charts at review. Keep source links and a data table available on small screens. Let the user preview the [selected report formats](report_visualizations.md) before approving them.

### Plan editor

- Offer **Edit statement** and **Edit fields** on the same draft. Show field origins as Provided, Suggested or Edited. Preserve explicit constraints, including exclusions, across revisions. Allow one-click acceptance of the whole plan.
- Suggest a title, market, buyer, geography, objective, primary audience, focus and news period. Offer optional website, known rivals, additional stakeholders, instructions and prior baseline. Keep named rivals as candidates to verify. Never invent a company URL or a private business goal.
- When the target is missing or ambiguous, show the rest of the draft and ask one focused question. For “Mercury competitors”, ask which company or product the user means and offer a website field. Do not silently choose an identity. Flag incompatible instructions before confirmation.
- Preview the public queries, providers, estimated time and cost, spending cap, storage period and report outline. Keep private notes separate. **Confirm and start** authorizes the displayed plan only. Changes refresh the preview. Saving and exporting the final report requires separate approval.

See [automated visual checks](visual_testing.md) for current desktop and mobile references. Extend the browser journey when each planned view ships.

## Screen and navigation plan

| View | Main content | Actions and states |
| --- | --- | --- |
| Home and history | New research, active and queued requests, resumable runs with expiry, approved briefs with dates | Start, resume, download or select a baseline. Explain empty history and expired runs. |
| New research | Short query or form, proposed statement and editable fields | Review suggestions, clarify ambiguities and confirm the plan. |
| Research progress | Per-rival collection and analysis status, source counts, elapsed time and remaining budget | Show degraded coverage and retry status. Allow cancellation and resume within the checkpoint lifetime. |
| Shortlist review | Ranked rivals, supporting links, fit scores and alternatives | Pause on uncertainty. Confirm, replace a rival, change scope or cancel. Explain when only a partial brief is possible. |
| Comparison | Three rival columns with cited pricing, features, positioning and news | Inspect passages, flag conflicts or replace a rival. Show gaps explicitly. |
| Brief review | Exact export preview, evidence details and revision controls | Request edits, reject or approve and save. Disable approval on broken references. Offer download after successful save. |
| Evaluation | Separate developer view of fixture results, failed cases, latency and cost | Inspect failed checks and compare versions. Show “No evaluation run yet” before results exist. |

### Dashboard example

| Request | Status | Action |
| --- | --- | --- |
| Slack | Collecting evidence for 2 of 3 rivals | Inspect progress |
| Shopify | Awaiting shortlist review | Review matches |
| HubSpot | Validating claims | View sources |
| Nike | Discovering competitors | Cancel |
| Notion | Queued, next in line | Cancel |
| Zoom | Completed | Open approved brief |

Three requests are active in this example. Shopify uses no execution slot while waiting. Show the current stage, completed branches, request ID, time and spend for each run. Switching views must never submit a second job or apply a decision to the wrong report.

### Review wireframe

```text
Company / market               As of date       Draft version
Primary audience               Additional sections
-------------------------------------------------------------
Brief preview                         | Evidence for [1]
  Decision summary                    | Publisher and title
  Comparison with inline links        | Published / retrieved
  Primary recommendation              | Supporting passage
  Additional stakeholder sections     | Open original source
  Gaps and conflicting evidence       | Flag issue
  Numbered sources                    |
-------------------------------------------------------------
Request revision        Reject        Approve and save
```

Use a wide comparison table and a collapsible evidence panel. Stack competitor cards and place evidence below the selected claim on narrow screens. Use visible keyboard focus, descriptive links, readable contrast and text labels for status. Keep the approval action visually distinct from navigation.

## Citation and export contract

1. Put a linked source number immediately after each externally verifiable claim, including summary statements and individual table entries. Link to the original page. Reuse its number throughout the brief and list all supporting sources for a combined claim.
2. End with a numbered bibliography containing publisher, page title, direct URL, publication or update date when known, and retrieval date. Mark missing dates explicitly. Search providers are discovery tools. Cite the underlying publication.
3. Prefer official pages for prices and features. Keep plan, currency, region, billing interval and unit together. Cite both sides of a contradiction and identify the unresolved difference. Do not count undated material as recent news.
4. Label recommendations and hypotheses separately from observations. Cite their factual premises. For missing evidence, state the search limitation without claiming that a feature or event does not exist.
5. Preserve source IDs behind display numbers. Check links against the evidence records after every edit. Render each selected artifact once so the download retains the reviewed numbers, links, charts and bibliography.

**Synthetic formatting example** — A fictional pricing claim would read “Acme Starter costs USD 12 per seat per month, billed annually in the US [1].” The illustrative Markdown below uses a reserved example domain.

```markdown
Acme Starter costs USD 12 per seat per month, billed annually in the US [[1]](https://example.org/pricing).

[1] Acme. [Starter pricing](https://example.org/pricing). Publication date unknown. Retrieved 2026-12-27.
```
