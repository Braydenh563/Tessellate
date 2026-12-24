"""Source text: the behaviour needs a laid-out browser; measured there, the source is pinned here.

L-whiteboard-1583: the board's Format panel opts in to panelMovable (move, resize, dock)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_format_panel_is_a_dialog_with_the_dialog_head():
    html = (ROOT / "frontend/index.html").read_text()
    start = html.index('<aside id="wb-format"')
    block = html[start : start + 400]
    assert 'role="dialog"' in block and 'class="wb-sidebar-head dialog-head"' in block


def test_help_says_it_moves():
    help_text = (ROOT / "src/tessellate/ai/help_topics_core_tail.py").read_text()
    assert "Drag its head to move or dock it" in help_text
