# Live validation · 2026-12-30

Both cases remain open. These checks used public sources and the working application at df3064b. No human pilot scores or independent relevance labels were collected. The counts below include the target and three rivals. Supplemental limitations are reviewed separately.

| Case | Prices | Features | Positioning | Recent news | Decision |
| --- | ---: | ---: | ---: | ---: | --- |
| Eylys India, previously approved Markdown | 4/4 | 4/4 | 0/4 | 0/4 | Partial. Rechecked the saved export. Audience evidence remains missing. |
| Zoom Workplace, US small teams, new draft | 0/4 | 1/4 | 0/4 | 1/4 | Failed. One misattributed limitation. Do not approve this draft. |

## Eylys India

The approved Markdown matched its stored SHA-256 digest. All six citation numbers had bibliography entries. A newer preview has different columns and was excluded from the approval check. Fresh reads matched all 26 saved feature excerpts after normalizing punctuation and case. Text matching checks attribution only. It cannot establish clinical efficacy or independent product quality.

| Product | INR per item | Verification |
| --- | ---: | --- |
| [Eylys](https://eylys.com/products/eylys-eye-care-kit) | 3,599 | The page lists 3,999. The single-item offer in page data applies a 10% discount. Confirm checkout eligibility before purchase. |
| [AGARO Supreme](https://www.amazon.in/dp/B0D5HQ86ZL) | 4,559 | Active Amazon.in offer for the replacement model. The original Elite listing does not support this price. |
| [Enmode](https://enmode.in/) | 3,299 | Direct vendor listing. |
| [Caresmith Revive](https://caresmith.com/products/revive-eye-massager) | 3,999 | Vendor listing sold out. The [Amazon.in listing](https://www.amazon.in/dp/B0GJ65H3TH) had a separate active offer. |

The two marketplace prices are seller offers. Vendor stock and marketplace availability must stay separate. AGARO replacement skipped positioning and news. Those fields were missing for the other three. Original search coverage, per-run spend and end-to-end time could not be recovered from the approved file. No new paid Eylys calls.

## Zoom Workplace

Streamlit AppTest submitted a US small-team video conferencing query without named rivals. Tavily, Context.dev and Exa returned eight distinct ranked alternatives together. The initial three were Google Meet, Jitsi Meet and Microsoft Teams. For a comparison of hosted subscriptions I selected Google Meet, Microsoft Teams and Whereby. Whereby had support from all three discovery providers. I chose its general pricing page, which required another click for the Meetings plans.

Discovery took 22.59 seconds and collection took 5.79 seconds. These are separate action times, excluding shortlist review, manual checks and preview. One pass used three discovery searches and eight Tavily collection searches, with no retries. Seven GPT-4.1 Mini calls reserved USD 0.07 and reported USD 0.0063704 through OpenRouter. Search credit costs are unknown. No trace upload. The isolated store had zero approved reports after reopening the draft and generating Markdown and HTML previews.

### Manual checks outside the generated draft

The values below are reference observations. No values were inserted into the draft. Currency symbols are preserved as displayed. Check region, billing and plan terms again before using a quote.

| Vendor | Observed terms | Reason to review |
| --- | --- | --- |
| [Zoom Workplace Pro](https://www.zoom.com/en/products/collaboration-tools/zoom-workplace-pro/) | $14.16 per user per month on annual terms, 100 participants and 30-hour meetings | Static retrieval encountered a redirect. The cited feature excerpt came from a Japanese locale. The English page corroborates the two meeting limits. |
| [Google Workspace Starter](https://workspace.google.com/pricing?hl=en_us) | Meet is bundled. The US page showed a $7 standard monthly rate per user and 100 participants. | The original generic page rendered INR locally. Promotions and the subscription commitment require separate checks. |
| [Microsoft Teams Essentials](https://www.microsoft.com/en-us/microsoft-teams/compare-microsoft-teams-business-options) | $4 per user per month paid yearly, including calls and file sharing | The selected 300-user identity-management statement belongs to Microsoft 365 cards on the same page. Reject it as an unqualified Teams constraint. |
| [Whereby Meetings Pro](https://whereby.com/information/meetings/pricing) | $10.99 per host per month, 100 participants | The [pricing hub](https://whereby.com/information/pricing) also offers an embedded product. A host license is a distinct unit. |

The [Teams news citation](https://windowsreport.com/microsoft-teams-august-and-september-updates-add-copilot-and-meeting-improvements) describes a product update. No rival had both supported features and positioning. The draft correctly withheld the price comparison.

## Zoom rerun · 2026-12-30

A second US small-team run used the same query and three selected alternatives. All three search providers contributed to eight distinct results. The first three were Google Meet, Jitsi Meet and Whereby. I retained Microsoft Teams for comparison with the earlier run. The [Chromium capture workflow](../README.md#rendered-saas-pages) provided page content for all four products. I switched the Google source to the [Meet product page](https://workspace.google.com/products/meet/) and Whereby to its [Meetings plans](https://whereby.com/information/meetings/pricing). These input changes mean the difference cannot be attributed solely to the code.

| Supported fields including target | Original | Rerun after review |
| --- | ---: | ---: |
| Pricing | 0/4 | 1/4 |
| Features | 1/4 | 4/4 |
| Audience | 0/4 | 3/4 |
| Recent news | 1/4 | 1/4 |

[Teams Essentials](https://www.microsoft.com/en-us/microsoft-teams/compare-microsoft-teams-business-options) retained the annual commitment and per-user unit. The unrelated Microsoft 365 limit disappeared. [Zoom](https://www.zoom.com/en/products/collaboration-tools/zoom-workplace-pro/) showed INR alongside a dollar comparison table. The dollar symbol alone could not establish US currency. Google rendered INR for Workspace and the Meet page supplied no explicit US subscription. Whereby lacked an unambiguous currency and billing commitment for the selected view. Keep the three price gaps. Google Meet still lacks verified audience evidence.

The first pass accepted a Google release index excerpt that described rollout timing without identifying a change. A local replay excluded it and two non-US feature snippets. Verified that the revised Markdown citation numbers resolve and all four products appear in HTML. No report was approved. This case remains below acceptance.

Streamlit discovery took 22.06 seconds and collection 3.15 seconds. These exclude rendering, review, preview and export. Seven model calls reserved USD 0.07 and reported USD 0.0044728. Three discovery searches and eight collection searches used separate credits with unknown cost. No retry or LangSmith upload.

## Zoom pricing replay

On 2026-12-30 I refreshed the four prices using [these capture commands](../README.md#usd-views-and-bundled-subscriptions) and kept the checked rerun’s non-price evidence. The replay recovered four offers without paid searches, model calls or an external trace. It did not repeat discovery or measure end-to-end pilot latency.

| Product | USD monthly basis | Terms and evidence |
| --- | ---: | --- |
| [Zoom Workplace Pro](https://www.zoom.com/en/products/collaboration-tools/zoom-workplace-pro/) | 14.16 per user | Selected US Dollar in the vendor’s currency control. Annual billing. |
| [Google Meet in Workspace Business Starter](https://knowledge.workspace.google.com/admin/getting-started/editions/compare-business-editions) | 7 per user | [Suite billing table](https://knowledge.workspace.google.com/admin/billing/compare-flexible-and-annual-fixed-term-payment-plans) with a monthly payment under an annual commitment. This rate buys the suite. |
| [Microsoft Teams Essentials](https://www.microsoft.com/en-us/microsoft-teams/compare-microsoft-teams-business-options) | 4 per user | Paid yearly. USD inferred from the US page. |
| [Whereby Meetings Pro](https://whereby.com/information/meetings/pricing) | 10.99 per host | Monthly selected. One host, VAT excluded. The vendor declares USD below the plan cards. |

The separate unapproved preview contains four rates and both Google citations. The chart stays suppressed because tier names, units and billing terms differ. Google Meet still lacks supported audience evidence. The case remains open for human review.

## Google Meet audience replay

The [Google Workspace guide for small businesses](https://knowledge.workspace.google.com/admin/getting-started/quick-start-guide-for-small-businesses) recommends Google Meet for team and client meetings. The guide heading identifies the buyer segment. The body names the product and use case. The verified audience is small businesses. No claim about all small teams or product exclusivity follows from this evidence.

Rechecking the same-day draft preserved all four rates and both bundle citations. The new Markdown and HTML previews have supported pricing, features and audience for all four products. News remains supported for one. Checked the audience citation at 1440 and 390 pixels. No new search or model credits, report approval or human pilot result.

## Regression cases and follow-up

1. Put two plans on one page. Attach a user limit only to the first plan and verify that the second never inherits it.
2. Serve an out-of-market currency, an introductory discount and an annual rate together. Require the selected region, unit and commitment to match before plotting.
3. Separate a pricing hub from its product page. Require the reviewer to confirm the exact page. Keep host licenses separate from user seats.
4. Test explicit video conferencing features and buyer descriptions in official plan cards. Reject unrelated products and preserve missing fields. Repeat the live check after offline regression tests pass.
