# Report visualization strategy

**Phase 4.3.5** — Custom product briefs compare supported offers checked on the same date within a single market. One-time prices retain item units and variant labels. Subscription bars require matching tier names, currency, unit, rate period and billing commitment. Short feature phrases are taken from cited passages. Longer descriptions stay in the comparison table. The timeline requires five dated reports. Disputed claims stay outside charts and appear in a separate section.

**Phase 4.2** — Price bars, a feature mention matrix, a market share pie and an event timeline are available in review and standalone HTML. Markdown retains the evidence table. Optional ZIPs include static images. Other views below remain planned.

## Reader experience

Start with the decision summary, then show the most useful supported comparison beside its takeaway. Follow with competitor profiles, stakeholder implications, limitations and a shared bibliography. Show the target alongside the three rivals when comparable evidence exists. The target never counts as a rival.

Default to automatic chart selection. Let readers request specific views or choose tables only. Preserve a visible reason when a requested chart cannot be drawn. A reader should be able to trace any plotted value to its supporting record without relying on hover or color alone.

| Reader question | Preferred view | Evidence required |
| --- | --- | --- |
| What would the same buyer pay? | Horizontal price bars | At least two comparable offers with region, tier, currency, unit and billing terms |
| Which workflows do products support? | Feature matrix with text labels and colored symbols | Per-feature evidence for each stated capability or explicit exclusion |
| What changed recently? | Event timeline | At least five distinct dated developments across the selected products in the news window |
| How do competitors pitch themselves? | Messaging and channel matrix | Cited examples of brand claims and channel activity |
| Where might we differentiate? | Positioning or opportunity matrix | Defined axes, scoring criteria and evidence for each placement |
| How do capabilities compare? | Optional radar chart | Same rubric and scale across at least three fully evidenced dimensions |
| What merits investigation? | SWOT table | Cited observations separated from strategic interpretations |
| How is the market evolving? | Historical trend chart | At least two dated, comparable snapshots with consistent definitions |

Start with prices, features and events. Add the other views as their data requirements are met. Consultants and founders can emphasize trade-offs, executives and analysts can emphasize developments, and agencies can emphasize messaging. Never infer sales, market share or engagement from search rank or posting frequency.

## Evidence and rendering

The Collector retrieves public evidence for the target and rivals within the confirmed budget. The Analyst returns typed observations. The Orchestrator selects the reader question. Deterministic Python functions validate and render each view. No additional agent is required.

1. Store entity and target/rival role, metric, raw value, unit, currency, geography, plan, billing period, observation date, source IDs and evidence status. Keep reported values, calculations and interpretation distinct.
2. Group compatible observations with Pandas. Preserve original values plus any transformation, formula and dated conversion source. Never silently combine monthly and annual commitments or per-seat and flat prices.
3. Represent unknown, contact sales, conflicting and explicitly unavailable as distinct states. Only plot verified numbers. Keep omitted entities in the supporting table with an explanation.
4. Build Plotly figures from the validated rows. Include units, dates, a plain-language takeaway, visible numbered citations and an accessible table. Link each table row to the evidence. Label inferred scores and publish the rubric.
5. Render the approved formats from the same snapshot. Bind approval to the report version and a manifest of file digests. Regeneration after a material edit requires fresh review.

**Synthetic example** — A USD 120 annual per-seat contract converts to USD 10 per seat per month, billed annually. A USD 15 monthly flat subscription belongs in a separate group. If the third vendor requires a quote, show “Contact sales”. With only one observation per comparable group, show a table and explain why no ranking is available.

## Feature matrix

Product names sit above their columns. Rows with evidence for more products appear first, with alphabetical ordering for ties. Green checkmarks indicate a source mention. An amber exclamation mark means the sources did not confirm the feature. Neither state establishes availability on a specific plan.

For Asana and its competitors, combine accepted product excerpts with explicit inclusions on the same official pages used for pricing. Recognize plan lists and positive comparison cells, ignoring trial-only rows and missing values. Normalize singular and plural forms and related labels such as “reports” and “reporting.” The comparison table and product profiles show at most five features. Rank by distinct supporting URLs, then software-team workflow relevance, then alphabetical order. The matrix retains all normalized mentions. Keep pricing in the shared comparison and eligible charts. The Sources toggle contains the bibliography and supporting excerpts.

Research the main product alongside three rivals. Show it first in the feature matrix and comparison table. New Asana runs use the same search, extraction and validation steps for all four products. Earlier runs without target evidence display unknowns. The Canvasport sample uses a fictional reference sheet.

Each head-to-head section lists the competitor’s pros and cons relative to the main product. Cite comparable entry prices and free plan limits where available. Mark one-sided feature mentions as unconfirmed on the other side. Each competitor profile describes its intended users and workflow, then gives up to five cited features with usage examples. The examples illustrate how to use a capability and do not verify availability on a specific plan.

## Target audience and market share

Use vendor passages naming buyer segments for the target audience column. Show gaps when a passage only mentions generic users. The planned buyer, vendor audience and report reader are distinct.

Fetch the [6sense category](https://technographics.6sense.com/project-collaboration) once during Asana collection. Check the category, row count, unique tool names, customer total and published percentage rounding. Store the date, denominator and matching product counts with the Asana profile. Match product names exactly, including the Jira Software alias. Do not assign suite-wide counts to monday dev. Never normalize just the selected vendors to 100%. The chart and text use the same counts. Canvasport uses a fictional single-choice survey.

## Pricing decisions

The comparison retains a pricing summary even when the reader skips charts or no offers qualify. A numeric comparison uses the full commitment amount before display rounding. For example, USD 8 per user per month billed annually matches USD 96 per user per year, while USD 96.01 conflicts. A complete rate on the official pricing page qualifies directly. Historical search-based records require agreement across distinct paths. Different billing settings on the same page count as a single source.

Group competitor prices by region, currency, unit, period and observation date. Include matching target rates and state both dates if they differ. A chart requires two vendors in one category with the same billing commitment. Show all verified paid offers on that basis once, including plans without a peer. Striped bars denote annual billing and solid bars denote monthly billing. Each label names the commitment. An annual quote for a known team size is divided by the selected user count and 12 before rounding. The comparison identifies the team size and the Sources section retains the original quote.

Entry includes Entry, Basic, Starter, Standard, Unlimited, Core, Team and Essentials. Advanced includes Premium, Business, Advanced and Pro. Other plans keep their own names. These categories help navigate prices. Feature parity requires separate evidence.

## Delivery formats

| Surface | Delivery decision |
| --- | --- |
| Streamlit | Interactive charts with keyboard-accessible evidence tables and stacked mobile layouts |
| Standalone HTML | Downloadable report with embedded Plotly assets and sanitized report data. Test offline with external requests blocked. |
| Markdown | Retain the standalone text and table export. Offer a ZIP containing Markdown and relative PNG assets rendered by Kaleido. |
| PDF | Next priority after the initial release. Use static figures and check pagination, captions and links. |
| PowerPoint and Excel | Future presentation and data exports |

If static image rendering fails, keep the reviewed draft and offer a separately previewed table-only export. Do not silently remove an approved chart or expose private notes, prompts or provider responses in embedded data.
