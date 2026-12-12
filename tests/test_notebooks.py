"""The study notebooks must run top to bottom and stay clean.

Each notebook's code cells run in order in one namespace, outside Colab and
without an API key, so the live AI cells skip themselves. IPython's display is
replaced by a stub because IPython is not a project dependency.
"""

import json
import os
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NOTEBOOKS = sorted((ROOT / "notebooks").glob("*.ipynb"))
COLAB = "https://colab.research.google.com/github/unqbit/AI_PyGame/blob/main/notebooks/"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def source(cell: dict) -> str:
    return "".join(cell["source"])


def test_there_are_notebooks():
    assert len(NOTEBOOKS) >= 9


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: p.name)
def test_notebook_is_clean(path):
    nb = load(path)
    assert nb["nbformat"] == 4
    cells = nb["cells"]
    assert cells[0]["cell_type"] == "markdown"
    assert f"{COLAB}{path.name}" in source(cells[0]), "first cell must open this notebook in Colab"
    for cell in cells:
        if cell["cell_type"] == "code":
            assert cell["outputs"] == [], "outputs must be cleared"
            assert cell["execution_count"] is None
    text = path.read_text(encoding="utf-8")
    assert "sk-ant-" not in text


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: p.name)
def test_study_guide_links_notebook(path):
    guide = (ROOT / "docs" / "STUDY.md").read_text(encoding="utf-8")
    assert f"notebooks/{path.name}" in guide
    assert f"{COLAB}{path.name}" in guide


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: p.name)
def test_notebook_runs(path, monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    monkeypatch.chdir(ROOT / "notebooks")
    monkeypatch.delitem(sys.modules, "google.colab", raising=False)
    shown = []
    ipython = types.ModuleType("IPython")
    display = types.ModuleType("IPython.display")
    display.Image = lambda data=None, **kw: data
    display.display = shown.append
    ipython.display = display
    monkeypatch.setitem(sys.modules, "IPython", ipython)
    monkeypatch.setitem(sys.modules, "IPython.display", display)
    monkeypatch.setattr(sys, "path", list(sys.path))

    namespace = {"__name__": "__main__"}
    for i, cell in enumerate(load(path)["cells"]):
        if cell["cell_type"] != "code":
            continue
        try:
            exec(compile(source(cell), f"{path.name}[{i}]", "exec"), namespace)  # noqa: S102
        except Exception as e:
            pytest.fail(f"{path.name} cell {i} failed: {e!r}")

    out = capsys.readouterr().out
    assert "Traceback" not in out
    if path.name == "06_pygame.ipynb":
        assert len(shown) == 2 and all(png.startswith(b"\x89PNG") for png in shown)
    if path.name == "08_test_deploy.ipynb":
        assert " passed" in out and "All checks passed!" in out
    if path.name == "05_claude_api.ipynb":
        assert "skipped: no API key" in out
    os.environ.pop("PYGAME_HIDE_SUPPORT_PROMPT", None)
