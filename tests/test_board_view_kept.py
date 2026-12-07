"""A board's view (pan and zoom) is kept past a reload, per device (WHITEBOARD 1340 "saving the view with the board", OPEN F2).

Until now `wbBoardViews` was memory for the session. The same view is written to `prefs` under `wb-view-<id>` when the board is left
and when the page is hidden, and read back when the session has none. The restore rule (a view that shows too little of the content is
dropped and the board framed) is the one that already guarded the session copy, so a stale view cannot leave a board blank.
Driven in Chromium 2026-11-10: pan and zoom a board, reload, open it again (numbers in the remaining file).
"""

from tests._app_js import frontend_text

WB = frontend_text("whiteboard.js") + frontend_text("whiteboard-shapes.js")
GROUPS = frontend_text("whiteboard-groups.js")


def test_the_view_is_written_to_prefs_when_the_board_is_left_and_the_page_hidden():
    assert 'prefs.set(`wb-view-${id}`, JSON.stringify({ x: t.x, y: t.y, k: t.k, fitted }));' in WB
    assert 'window.addEventListener("pagehide", wbRememberBoardView);' in WB


def test_the_restore_reads_the_stored_view_when_the_session_has_none_and_checks_it_the_same_way():
    assert "const kept = boardId == null ? null : wbBoardViews.get(boardId) || wbRememberBoardView.stored(boardId);" in GROUPS
    start = WB.index("wbRememberBoardView.stored = (id) => {")
    body = WB[start : start + 600]
    assert "Number.isFinite(view.x) && Number.isFinite(view.y) && Number.isFinite(view.k)" in body and "catch" in body
    assert "wbViewShowsContent(saved, bounds, free)" in WB


def test_a_view_a_fit_put_there_is_not_kept_across_a_switch():
    """Owner, 2026-12-07: switching boards "doesnt refocus on the centre of the content or fit it".

    A fitted view saved on leaving went stale when the content grew (measured 1440x900: after two items were added far
    away, the return kept k 1 with the content centre 450,300 px off and not all visible; now it refits to k 0.526, 0,0).
    """
    assert "const fitted = Boolean(wbFit.on);" in WB
    assert "const saved = kept && (restore || !kept.fitted) ? kept : null;" in GROUPS
