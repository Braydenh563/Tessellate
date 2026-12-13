"""Source text: the topic editor's keys run in a browser, so the handler and the words about it are read as text. L-mindmap-32.

In a map topic's editor plain Enter commits the name (as in every map tool), a second Enter on the
now-selected topic adds the sibling, and Shift+Enter is the new line. The toast and the Guide say so.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NODE = (ROOT / "frontend/js/whiteboard-map-node.js").read_text()
BOARDS = (ROOT / "frontend/js/whiteboard-boards.js").read_text()
GUIDE = (ROOT / "src/tessellate/ai/help_topics_core_tail.py").read_text()


def _keys() -> str:
    start = NODE.index("wbBuildMapNode.keys = function")
    return NODE[start : NODE.index("\n};", start)]


def test_plain_enter_commits_the_name_and_shift_enter_is_a_line():
    keys = _keys()
    assert 'event.key === "Enter" && !event.shiftKey && !event.altKey && !event.ctrlKey && !event.metaKey' in keys
    assert "isComposing" in keys
    # Shift alone no longer adds a sibling: only Alt does (Alt+Shift above).
    assert "event.altKey" in keys and "above: event.shiftKey" in keys
    assert 'event.key === "Enter" && (event.altKey || event.shiftKey)' not in keys


def test_the_toast_and_the_guide_say_what_enter_does():
    assert "Enter keeps the name, Enter again adds one beside it." in BOARDS
    assert "Enter or Esc keeps the name, Shift+Enter breaks the line" in GUIDE
    assert "typing, Enter breaks the line" not in GUIDE
