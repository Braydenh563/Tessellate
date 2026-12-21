"""Source text: the behaviour needs a laid-out browser; measured there, the source is pinned here.

L-mindmap-54: Cut, Copy and Paste are in a map's Edit menu (surface both, no board-only mark)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_clipboard_commands_serve_both_surfaces():
    js = (ROOT / "frontend/js/whiteboard-commands.js").read_text()
    for cmd in ("copy", "cut", "paste"):
        row = re.search(r'\{ id: "%s", [^\n]*' % cmd, js).group(0)
        assert 'surface: "both"' in row, cmd


def test_edit_menu_rows_are_not_board_only():
    html = (ROOT / "frontend/index.html").read_text()
    for cmd in ("cut", "copy", "paste"):
        row = re.search(r'<button[^>]*data-wb-cmd="%s"[^>]*>' % cmd, html).group(0)
        assert "data-wb-surface" not in row, cmd
