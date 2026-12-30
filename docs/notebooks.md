# Notebook roadmap

Streamlit serves business users. JupyterLab lets analysts inspect intermediate results and reproduce experiments. A future CLI can call the same service for repeatable runs. Keep prompts, provider adapters, graph construction, approval rules and rendering in the Python package. The UI and notebooks should only supply inputs and display results.

## Delivery by phase

Numbers give the final reading order. Build each notebook when its underlying capability is ready.

| Phase | Notebook | Experiment and completion check |
| --- | --- | --- |
| 1 | [07_human_in_the_loop.ipynb](../notebooks/07_human_in_the_loop.ipynb) | Review a synthetic brief, reopen its checkpoint, revise and explicitly approve a test version. Check rejection and replay. Compare desktop and mobile references or set `run_browser_checks = True` for fresh [Playwright checks](visual_testing.md). |
| 1.1 | [02_research_intake.ipynb](../notebooks/02_research_intake.ipynb) | Compare a short request with a structured form. Inspect field origins and unresolved ambiguity. |
| 1.2 | [10_parallel_research.ipynb](../notebooks/10_parallel_research.ipynb) | Submit four jobs for three slots, interrupt one and verify state isolation. Repeat with live latency measurements in Phase 5. |
| 2 | [01_search_providers.ipynb](../notebooks/01_search_providers.ipynb) | Compare simulated Tavily, Context and Exa results for one query. Inspect overlap, relevance and local replay time. Live cost and latency remain open. |
| 2 | [03_competitor_discovery.ipynb](../notebooks/03_competitor_discovery.ipynb) | Inspect ranking evidence and test aliases, exclusions and a tied shortlist. |
| 3 | 04_research_collector.ipynb | Inspect parallel retrieval, deduplication, dates and failed pages. |
| 3 | 05_analysis_agent.ipynb | Check extracted prices, features, positioning and news against supporting passages. |
| 4 | [06_orchestrator.ipynb](../notebooks/06_orchestrator.ipynb) | Visualize graph transitions and inspect typed state at handoffs. |
| 4 | [09_end_to_end_research.ipynb](../notebooks/09_end_to_end_research.ipynb) | Generate a cited briefing, inspect audience changes and verify the approved export. |
| 4 | [11_report_visualizations.ipynb](../notebooks/11_report_visualizations.ipynb) | Compare chart choices by stakeholder, test missing and conflicting evidence, trace citations and verify interactive and static exports across screen sizes. |
| 4.3 | [09_end_to_end_research.ipynb](../notebooks/09_end_to_end_research.ipynb) | Replay the [Eylys India and SaaS cases](release.md#acceptance-before-evaluation) through the shared service using [synthetic fixtures](../notebooks/custom_replay.py). Inspect shortlist approval, price units, evidence gaps and exported citations. Keep live runs opt-in. |
| 5 | [08_agent_evaluations.ipynb](../notebooks/08_agent_evaluations.ipynb) | Score two synthetic cases and change billing terms behind a valid citation. Compare prompt and model versions once held-out labels are ready. |

## Notebook standard

Open with the learning objective, concept and prerequisites. Follow with runnable examples, intermediate results, an experiment, assertions, observations and limitations. Keep an offline path for a fresh kernel. Use isolated temporary databases and simulated approvals only for explicitly labeled synthetic tests. Real runs require the same consent and human review as the app.

Use the optional uv notebook group for JupyterLab, ipykernel, IPython, nbformat and nbclient. Use Pandas, Plotly and Kaleido for report experiments in Phase 4. Reserve Matplotlib for evaluation plots as needed. Validate notebook structure and execute from a clean kernel using nbclient. Keep credentials, client data, machine-specific paths and output cells out of Git. Record executed checks in the handoff.
