"""A drawn shape is selected and the tool returns to Select (the owner,
2026-10-27; WHITEBOARD_PLAN decision 44). The pen and highlighter keep their
tool so strokes continue. Undo is the one `create` entry, so one step."""

from __future__ import annotations

from tests._app_js import frontend_text

WB = frontend_text("whiteboard.js")


def _commit_block() -> str:
    #: L634: the pen's commit moved to whiteboard-strokes.js, read after whiteboard-drag.js, which
    #: posts a sketch with the same line; so the search starts at the stroke handlers.
    #: L-whiteboard-109: the create goes through the board outbox, which pushes its one Undo step.
    start = WB.index("const res = await wbInstances.outbox.createSketch(sketchData);", WB.index("function wbInitStrokes("))
    return WB[start:start + 1600]


def test_a_shape_commit_selects_it_and_returns_to_select():
    block = _commit_block()
    assert "!isFreehand" in block
    assert 'selectWbItem("sketch", res.id)' in block
    assert 'wbSelectToolRef?.("select")' in block


def test_the_create_undo_entry_is_still_a_single_step():
    # L-whiteboard-109: pushed by the outbox's create (once it lands), not by the commit, so still one step.
    assert _commit_block().count("wbPushUndo(") == 0
    #: The follow-up: one create for every kind (sketch, card, object), one Undo step online or once it lands.
    create = WB[WB.index("async function create(kind, body, note = null)"):WB.index("async function makeNote(")]
    assert create.count("wbPushUndo(") == 1
    assert 'wbPushUndo({ action: "create", kind, id: res.id })' in create
    send = WB[WB.index("async function sendNew(job, headers)"):WB.index("async function sendAll(")]
    assert send.count("wbPushUndo(") == 1
    #: L-whiteboard-118: a card made with its note is one step with the note's, online (makeNote's, in the gesture) or once it lands.
    note = WB[WB.index("async function makeNote("):WB.index("function keepFile(")]
    assert note.count('wbPushUndo({ action: "noteMade"') == 1 and '{ action: "noteMade", entryId: job.noteId }' in send


def test_the_selection_follows_the_render_and_the_pen_is_untouched():
    block = _commit_block()
    assert block.index("renderWhiteboardNow()") < block.index('selectWbItem("sketch", res.id)')
    # The switch is guarded by the shape branch only.
    guard = block.index("if (!isFreehand)")
    assert guard < block.index('wbSelectToolRef?.("select")')
