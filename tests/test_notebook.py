from pathlib import Path

import pytest


@pytest.mark.parametrize(
    "filename",
    [
        "01_search_providers.ipynb",
        "02_research_intake.ipynb",
        "03_competitor_discovery.ipynb",
        "06_orchestrator.ipynb",
        "08_agent_evaluations.ipynb",
        "09_end_to_end_research.ipynb",
        "11_report_visualizations.ipynb",
        "07_human_in_the_loop.ipynb",
        "10_parallel_research.ipynb",
    ],
)
def test_offline_notebook(filename):
    nbformat = pytest.importorskip("nbformat")
    client = pytest.importorskip("nbclient")
    path = Path(__file__).resolve().parents[1] / "notebooks" / filename
    book = nbformat.read(path, as_version=4)
    nbformat.validate(book)
    client.NotebookClient(book, timeout=60, kernel_name="python3").execute(
        cwd=str(path.parent)
    )
