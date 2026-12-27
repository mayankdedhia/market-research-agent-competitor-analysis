# Research workspace and briefing design

## Who reads the report?

One person operates the local Streamlit app. The **primary audience** is a choice for each brief. It determines the opening question, executive summary and first implications section. The app needs no stakeholder accounts, saved personas or role permissions for this release.

**Proposed extension** — Let the author select additional stakeholder sections. Default to the primary audience alone. For example, a consultant preparing a client presentation could include an executive decision and an agency campaign test in the same document. Show the comparison and bibliography once. Reuse verified facts when changing audiences, regenerate only the affected prose and require approval of the new version.

| Audience | Section | What the reader can do |
| --- | --- | --- |
| Consultant | Client recommendation | Compare options, explain trade-offs and identify assumptions to verify with the client. |
| Executive | Decisions and watchlist | Prioritize a dated development, assess its impact and choose a signal to monitor. |
| Analyst | Changes since last review | Compare cited snapshots for matching products and periods. Mark the first report as a baseline if none was selected. |
| Founder | Differentiation opportunities | Identify buyer overlap, compare entry prices and select a hypothesis to test. |
| Social media agency | Messaging and sales experiment | Connect observed positioning to a proposed message, call to action and conversion metric. Label expected effects as hypotheses. |

## Screen and navigation plan

| View | Main content | Actions and states |
| --- | --- | --- |
| Home and history | New research, resumable runs with expiry, approved briefs with dates | Start, resume, download or select a baseline. Explain empty history and expired runs. |
| Scope | Company URL, product, buyer, geography, question, news window, primary audience and optional sections | Preview report outline, public queries, providers, budget and retention. Require consent to start. |
| Research progress | Per-rival collection and analysis status, source counts, elapsed time and remaining budget | Show degraded coverage and retry status. Allow cancellation and resume within the checkpoint lifetime. |
| Shortlist review | Ranked rivals, supporting links, fit scores and alternatives | Pause on uncertainty. Confirm, replace a rival, change scope or cancel. Explain when only a partial brief is possible. |
| Comparison | Three rival columns with cited pricing, features, positioning and news | Inspect passages, flag conflicts or replace a rival. Show gaps explicitly. |
| Brief review | Exact export preview, evidence details and revision controls | Request edits, reject or approve and save. Disable approval on broken references. Offer download after successful save. |
| Evaluation | Separate developer view of fixture results, failed cases, latency and cost | Inspect failed checks and compare versions. Show “No evaluation run yet” before results exist. |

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
5. Preserve source IDs behind display numbers. Check links against the evidence records after every edit. Render the approved Markdown once so the downloaded version retains the reviewed numbers, links and bibliography.

**Synthetic formatting example** — A fictional pricing claim would read “Acme Starter costs USD 12 per seat per month, billed annually in the US [1].” The illustrative Markdown below uses a reserved example domain.

```markdown
Acme Starter costs USD 12 per seat per month, billed annually in the US [[1]](https://example.org/pricing).

[1] Acme. [Starter pricing](https://example.org/pricing). Publication date unknown. Retrieved 2026-12-27.
```
