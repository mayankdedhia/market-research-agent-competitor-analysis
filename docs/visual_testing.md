# Visual regression checks

Use these checks when changing Streamlit screens, styles, report formatting or browser-facing dependencies. GitHub Actions runs the [Chromium workflow](../.github/workflows/visual.yml) for pull requests, pushes to main and manual dispatches. Each test starts a private loopback server on a free port with temporary SQLite storage and fictional data.

## Run from the repository root

```sh
uv sync --locked --group visual --group notebooks
uv run --locked --group visual --group notebooks playwright install chromium --only-shell
uv run --locked --group visual --group notebooks pytest -q tests/visual/browser_checks.py
```

To run the regular suite and the browser checks together, use the following command. The regular pytest command alone omits the browser suite so work without Chromium still runs.

```sh
uv run --locked --group visual --group notebooks pytest -q tests/test*.py tests/visual/browser_checks.py
```

## What the checks cover

The offline export test previews and approves HTML and a Markdown ZIP in temporary storage. It verifies each PNG and relative path, then opens the saved HTML in Chromium with networking disabled at 1440 and 390 pixels. It checks chart rendering, citations, the evidence table and horizontal overflow. Inspect the offline screenshots in visual-results after running the suite.

| State | Desktop at 1440 × 960 | Mobile width at 390 × 844 |
| --- | --- | --- |
| Plan | [Research scope and price bars](../tests/visual/baselines/desktop-plan.png) | [Stacked scope and chart](../tests/visual/baselines/mobile-plan.png) |
| Fields | [Ambiguous company](../tests/visual/baselines/desktop-fields.png) | [Stacked form](../tests/visual/baselines/mobile-fields.png) |
| Statement | [Clarified identity](../tests/visual/baselines/desktop-statement.png) | [Statement editor](../tests/visual/baselines/mobile-statement.png) |
| Progress | [Fourth request](../tests/visual/baselines/desktop-progress.png) | [Queue position](../tests/visual/baselines/mobile-progress.png) |
| Dashboard | [Three active requests](../tests/visual/baselines/desktop-dashboard.png) | [Stacked requests](../tests/visual/baselines/mobile-dashboard.png) |
| Review | [Comparison table and controls](../tests/visual/baselines/desktop-review.png) | [Competitor cards and controls](../tests/visual/baselines/mobile-review.png) |
| Shortlist | [Scores and replacement](../tests/visual/baselines/desktop-shortlist.png) | [Mobile choice](../tests/visual/baselines/mobile-shortlist.png) |
| Research coverage | [Desktop matrix](../tests/visual/baselines/desktop-coverage.png) | [Mobile matrix](../tests/visual/baselines/mobile-coverage.png) |
| Asana discovery | [Public shortlist before confirmation](../tests/visual/baselines/desktop-asana.png) | [Stacked product evidence](../tests/visual/baselines/mobile-asana.png) |
| Approved | [Revised report and download](../tests/visual/baselines/desktop-approved.png) | [Revised report and download](../tests/visual/baselines/mobile-approved.png) |

Both journeys verify Mercury blocks confirmation, enter a fictional website, open the statement editor, return to Canvasport, switch to Founder, start a synthetic run, follow three source links, replace Proofharbor with Inkpad, edit the recommendation, check approval is blocked with unapplied edits, apply the change, approve and inspect the downloaded Markdown. Layout assertions check horizontal overflow and selected headings, buttons and price rows. Screenshots cover the main content including evidence below the fold. The browser height expands only during capture. The Streamlit toolbar and sidebar are outside the comparison.

The Asana tests open the saved search, select three products, capture the charge disclosure and confirm that a missing-credentials run reaches review with all twelve fields marked missing with a 0/3 confidence score without contacting live providers. The mobile test dismisses the sidebar by tapping the backdrop.

The dashboard tests first claim three slots in temporary storage. Confirming the fourth plan displays its queue position. Cancelling the first lets the fourth reach review. The progress and dashboard images mask the metadata line containing random IDs and changing times. Playwright checks the record count before capture.

Use the locked Chromium version on macOS for reference images. Fonts and rendering can differ on other platforms. The mobile case tests a narrow Chromium viewport. Physical touch devices, Safari, Firefox and real research providers remain outside this suite.

## Reviewing a failure

1. Open the relevant PNG under `visual-results/` and its matching [baseline](../tests/visual/baselines). For CI failures, download the visual-results artifact within seven days. A failure screenshot shows the viewport when execution stopped.
2. A dimension change fails immediately. For matching dimensions, a pixel counts if any RGB channel differs by more than 24. More than 0.1% changed pixels fails the comparison and writes a white-on-black difference mask. Check actual and expected images side by side before deciding whether the change is intentional.
3. Fix unintended changes and rerun. For an intentional redesign, refresh locally with the command below, inspect every changed PNG, rerun without the flag and commit the reviewed baselines with the UI change. CI never updates baselines.

```sh
UPDATE_VISUALS=1 uv run --locked --group visual --group notebooks pytest -q tests/visual/browser_checks.py
```

For each new screen, add its stable synthetic state and interaction assertions in [browser_checks.py](../tests/visual/browser_checks.py). Avoid real client data, private reports, random IDs and timestamps in screenshots. Keep the browser tests separate from evidence-quality evaluations.
