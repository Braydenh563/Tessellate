"""Source text: closing the popup must hand the keyboard back to its note; the order of two calls decides it.

L-graph-40 (deep audit 2026-12-06 graph #8): Enter opened the popup, Escape
closed it, and the keyboard position reset to the first note in the payload
(`graphKeyboardId` 285 became 1 on the 500-note map), because the close
cleared the keyboard focus before giving the map its focus back, and the
map's focus handler falls back to the first note.
"""

from tests._app_js import with_pieces

GRAPH = with_pieces("graph.js")


def test_close_restores_the_keyboard_note_before_the_map_takes_focus():
    start = GRAPH.index("async function closeGraphPopup(")
    body = GRAPH[start : GRAPH.index("\n}\n", start)]
    assert "const resume = graphKeyboardId;" in body
    cleared = body.index("clearGraphKeyboardFocus();")
    restored = body.index("graphKeyboardId = resume", cleared)
    assert restored < body.index('$("graph-box")?.focus(', cleared)
