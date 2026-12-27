from pathlib import Path

import pytest


def test_offline_notebook():
    nbformat = pytest.importorskip("nbformat")
    client = pytest.importorskip("nbclient")
    path = Path(__file__).resolve().parents[1] / "notebooks/07_human_in_the_loop.ipynb"
    book = nbformat.read(path, as_version=4)
    nbformat.validate(book)
    client.NotebookClient(book, timeout=60, kernel_name="python3").execute(
        cwd=str(path.parent)
    )
