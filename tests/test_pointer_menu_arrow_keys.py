"""Source text: the behaviour needs a laid-out browser; measured there, the source is pinned here.

L-mindmap-1908: an open pointer menu (no id, no controlling button) takes ArrowDown, ArrowUp, Home and End."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_delegated_walker_accepts_an_open_action_menu():
    js = (ROOT / "frontend/js/navigation.js").read_text()
    walker = js[js.index('const list = target.closest(\'.doc-dock-menu-list, [role="menu"], [role="listbox"]\')') :][:900]
    assert '.action-menu:not(.hidden)' in walker
