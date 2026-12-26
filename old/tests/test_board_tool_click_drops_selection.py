"""Source text: the behaviour needs a laid-out browser; measured there, the source is pinned here.

L-whiteboard-1580: a rail click that leaves Select drops the selection, as the tool keys do."""
from pathlib import Path

SRC = (Path(__file__).resolve().parents[1] / "frontend/js/whiteboard-render.js").read_text()
KEYS = (Path(__file__).resolve().parents[1] / "frontend/js/whiteboard-menus-keys.js").read_text()


def test_rail_click_clears_like_the_keys():
    start = SRC.index('toolGroup.addEventListener("click"')
    block = SRC[start : start + 700]
    assert 'btn.dataset.tool !== "select"' in block and "clearWbSelection()" in block
    assert 'mapped !== "select"' in KEYS and "clearWbSelection()" in KEYS
