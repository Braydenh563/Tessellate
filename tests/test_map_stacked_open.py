"""A map built through the nodes route opens laid out, not stacked (L-mindmap-45).

Measured in the app: 27 topics made by POST /whiteboard/boards/{id}/nodes opened with 20 overlapping pairs; with
the open-time tidy, 0. The browser half is source text here.
"""

from tests._app_js import frontend_text


def test_opening_a_map_tidies_it_once_when_its_topics_are_stacked():
    tidy = frontend_text("whiteboard-map-tidy.js")
    assert "async function wbMapTidyFresh({ onlyStacked = false } = {})" in tidy and "if (!stacked) return;" in tidy
    board = frontend_text("whiteboard.js")
    at = board.index("await wbMapTidyFresh({ onlyStacked: true });")
    assert ".parts.phases.open(frame, showNow);" in board[at - 160 : at], "measured after the render: a topic's size only exists once drawn"
    assert board.index("await wbMapTidyFresh({ onlyStacked: true });") < board.index('if (got !== "framed") frame();')
    assert "const staged = big && !wbIsMap();" in board, "only a board is framed inside its open; a map after its tidy"


def test_a_free_map_is_never_moved_on_open():
    tidy = frontend_text("whiteboard-map-tidy.js")
    assert 'if (!wbIsMap() || wbMapLayout() === "free") return;' in tidy
