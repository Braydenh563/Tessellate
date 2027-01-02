"""Source text: the "created" notice follows a rename, and "Put on" offers Undo (L-whiteboard-9602)."""

from __future__ import annotations

import shutil

import pytest

from tests._app_js import frontend_text
from tests._js_run import function, run


@pytest.mark.skipif(not shutil.which("node"), reason="node runs the rewording")
def test_a_named_board_is_named_in_its_notice():
    words = {"textContent": "Mind map “Untitled map 1” created. Tab adds a branch."}
    stands = f"""const words = {words!r};
const made = {{ about: "board-made", querySelector: () => words }};
const other = {{ about: "greeting", querySelector: () => {{ throw new Error("not mine"); }} }};
const document = {{ querySelectorAll: () => [other, made] }};
const wbBoardPutStep = {{}};"""
    said = run(function("whiteboard-textedit.js", "wbBoardPutStep.renamed"), stands,
               'wbBoardPutStep.renamed("The “big” $& shed"); return [words.textContent, made.toastText];')
    assert said == ["Mind map “The “big” $& shed” created. Tab adds a branch."] * 2


def test_the_created_notices_are_the_ones_renamed():
    boards = frontend_text("whiteboard-boards.js")
    #: Three: a map (by finger and by keyboard) and a board.
    assert boards.count('about: "board-made"') == 3
    step = frontend_text("whiteboard-textedit.js")
    step = step[step.index("function wbBoardPutStep(") :].split("return wbPushCall", 1)[0]
    assert "if (after.title) wbBoardPutStep.renamed(after.title);" in step


def test_put_on_offers_the_undo_that_is_on_the_stack():
    attach = frontend_text("attach-to.js")
    put = attach[attach.index("const card = { entry_id: entry.id") - 800 :].split("} catch (error)", 1)[0]
    #: The stack's own entry, awaited: the undo bundle's stand-in answers with a promise.
    assert "const step = await pushMadeUndo(" in put
    assert "settleUndoFromToast(step);" in put and 'also: { label: "Undo", run: undo }' in put
    #: A note already there is not written again: its Undo would delete the card that was.
    assert put.index("nodes.some((node) => node.entry_id === entry.id)") < put.index('apiJson("/whiteboard/nodes"')
