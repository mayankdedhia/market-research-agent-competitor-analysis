# Week 3 Zoom showcase

Aim for 3 minutes 30 seconds, following the [release outline](release.md#loom-walkthrough-for-the-project-owner). The central question is whether a small US software team should spend time evaluating Jira alongside Asana.

For a visual explanation, open [system components](architecture.md#system-components), [human review](architecture.md#control-flow) and [evaluation](evaluation_strategy.md#evaluation-architecture). The [agent workflow](architecture.md#agent-workflow) illustrates the custom research path. Use [parallel collection](architecture.md#concurrent-requests) for the Asana demo.

## Before recording

- Share a clean browser window. Keep credentials, private notes, notifications and unrelated tabs off screen. Increase the zoom until citations are legible.
- Start Streamlit with `uv run --group notebooks streamlit run app.py --server.address 127.0.0.1`. Open **Asana discovery** and rehearse **Compare providers**. The saved search opens without a provider call. **Confirm shortlist** starts paid collection.
- Open the [saved HTML report](../visual-results/asana-comparison.html) in a second tab. Locate the feature matrix, Jira section and Source 4. Keep the [public Markdown example](../examples/asana.md) as backup.
- Prepare a separate **Try Canvasport sample** review for a predictable edit and export. Label it fictional. If you have a matching Asana draft ready for review, stay with Asana instead.
- Queue an actual coding prompt from your development history, its corresponding change and a test. For the evaluation work, inspect `git show df3064b -- tests/test_evaluation.py` and [Notebook 08](../notebooks/08_agent_evaluations.ipynb). Avoid displaying unrelated chat history.
- Run `.venv/bin/python -m notebooks.evaluate` and leave the results visible. Rehearse once with a timer.

## Screen cues and suggested narration

### 0:00–0:25 · Start on the finished feature matrix

“Imagine we're a small software team using Asana. We plan work in sprints. Is Jira worth a trial? I built a market research agent to help someone answer that question and show their team where the evidence came from.”

Point to Asana, Jira, ClickUp and Trello. Give the viewer a moment to read the matrix.

### 0:25–1:05 · Show who decides what

Switch to **Asana discovery**. Expand **Compare providers**, then open one candidate's selection evidence.

“This is a saved discovery run. I scoped it to small software teams in the US. Tavily, Context.dev and Exa surfaced different candidates. I can inspect why each product ranked, then choose which three deserve a deeper look. I'd include Jira because sprint planning matters to this buyer.”

If doing a live run, confirm the three rivals here and show progress briefly. Say that the finished report you'll open is from an earlier run. Otherwise leave confirmation untouched.

### 1:05–1:50 · Trace one claim

“After confirmation, the app researches the target and three rivals in parallel. The model selects passages. The app checks those selections against the retrieved text, and a rule-based critic can request one more pass for gaps. Here's what that looks like in the brief.”

Open Jira in the saved HTML. Follow citation 4 to the evidence entry. Return to the feature matrix.

“Jira's documentation describes Scrum boards for sprint planning. That gives me a reason to test it. An amber cell elsewhere just means we didn't confirm the feature. I wouldn't use that to claim Asana lacks it.”

If there's time, point to the pricing chart. Explain that Jira's sample assumes ten users and annual billing. The monthly figure is an equivalent rate.

### 1:50–2:30 · Make a visible change

If using Canvasport, say “I'm switching to a fictional example so I can show the review controls consistently.” Under **Leave out of the brief**, select Proofharbor. Apply the revision and point out Inkpad and its updated sources. If using Asana, edit the suggested next step to “Trial Jira with one team for one sprint and verify the plan includes the workflows we need.”

“I'm responsible for the final recommendation. I can revise it or reject the draft. Before I approve, I check the exact file I'm going to share.”

Choose **Preview selected files**, then **Approve and save** on the demo draft. Download and open Markdown. Show the changed text or lineup.

### 2:30–3:05 · Show how you tested it

Show the real prompt and matching diff briefly. Explain what you asked for and which part you verified yourself. Show the billing example in Notebook 08 and the offline runner output.

“A price can have the right number and still be misleading. If I change an annual commitment to monthly, the evaluator should flag it. Both synthetic cases passed the baseline, with 19 out of 19 expected facts each. Those tests also check that export requires approval.”

### 3:05–3:30 · Close with a failure and the next test

Show the Zoom rows in the [Phase 5 results](phase5_results.md).

“The first Zoom Workplace run missed all four prices and assigned a Microsoft 365 restriction to Teams. After a rerun and local corrections, the preview covers all four prices. Three news gaps remain, and approval is still pending. My success target is eight out of ten users exporting a brief they'd share in under 15 minutes. That pilot is still ahead.”

## If you have another minute

Show the Eylys India audit in the same validation table. All four prices and 26 feature excerpts matched the checked sources. Positioning and news remained unresolved. Point out that AGARO Supreme was a replacement model with its own offer. A price for Supreme cannot be assigned to Elite. This shows how the same evidence problem appears in physical products and subscription plans.
