"""WHITEBOARD_PLAN decision 42: turning a frame turns what lies wholly inside it.

The grip's drag captures the frame's contents at its start (the rule a title
drag uses), turns each about the frame's centre by the same delta, carries the
frame and its contents in one Undo step, and Ctrl turns the frame alone. The
centre maths is pure, so it runs in node; the wiring is read from source.
"""

from __future__ import annotations

from tests._app_js import frontend_text
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WB = frontend_text("whiteboard.js")


def _fn(name: str) -> str:
    start = WB.index(f"function {name}(")
    return WB[start : WB.index("\n}\n", start) + 3]


def test_the_grip_captures_contents_at_start_and_turns_them_with_one_delta() -> None:
    rotate = WB[WB.index("function objectRotateDrag()") :][:3600]
    assert "wbFrameTurnOrigin(d," in rotate, "the start captures the contents once"
    assert "ctrlKey" in rotate and "metaKey" in rotate, "Ctrl turns the frame alone"
    assert "wbFrameTurnLive(d)" in rotate and "wbFrameTurnEnd(d" in rotate
    assert "wbFrameContents(frame)" in _fn("wbFrameTurnOrigin"), "the same rule a title drag uses"
    live = _fn("wbApplyFrameTurn")
    assert "wbTurnAbout(" in live and "wbTransformPathD(" in live
    assert "rotation" in live


def test_one_undo_step_covers_the_frame_and_its_contents() -> None:
    end = _fn("wbFrameTurnEnd")
    assert "wbPushDragUndo(" in end and "action: \"move\"" in end
    assert "before: entry.before" in end


def test_a_cancelled_turn_puts_the_contents_back() -> None:
    rotate = WB[WB.index("function objectRotateDrag()") :][:1800]
    assert "wbFrameTurnRevert(d)" in rotate


def test_the_grip_title_names_the_contents_and_ctrl() -> None:
    # BD3 builds the grip lazily from the item kind (`wbEnsureHandles`).
    assert ".attr(\"title\", wbRotateGripTitle(kind))" in WB
    assert "Ctrl turns the frame alone" in _fn("wbRotateGripTitle")


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_a_point_turns_about_the_frame_centre() -> None:
    fn = _fn("wbTurnAbout")
    script = fn + "\nconsole.log(JSON.stringify([wbTurnAbout(100,100,150,100,90), wbTurnAbout(100,100,100,100,45), wbTurnAbout(0,0,10,0,180)]));"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    a, b, c = json.loads(out)
    assert [round(v, 6) for v in a] == [100, 150]  # a quarter turn clockwise on a y-down board
    assert [round(v, 6) for v in b] == [100, 100]
    assert [round(v, 6) for v in c] == [-10, 0]


def test_no_new_top_level_state() -> None:
    assert not re.search(r"^(let|var) wbFrameTurn", WB, re.M)


def test_standing_a_frame_upright_stands_up_what_it_holds() -> None:
    """The 22-10 bug doc: the double-click reset the frame and left its contents
    turned (scratchpad/ui-sweeps/wb1025-frameup.js: 88 and 88 to 0 and 0, one
    Undo puts both back)."""
    reset = _fn("wbResetRotation")
    assert "wbFrameTurnOrigin(item, alone)" in reset
    assert "wbFrameTurnLive(item)" in reset and "wbFrameTurnEnd(item," in reset
    assert "wbResetRotation(turn, e.ctrlKey || e.metaKey)" in WB


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_a_turned_frame_still_holds_what_its_turn_carried_out_of_its_upright_box() -> None:
    """L-whiteboard-83: a 600x300 frame turned 42 degrees carries a note at its far end well
    outside the frame's upright rectangle, so the reset's capture (the upright-rectangle rule)
    missed it and it stayed tilted (measured: reset left the note at 314,255 and 42 degrees).
    A turned frame holds what is inside its own turned rectangle, by the item's centre."""
    holds = _fn("wbFrameHolds")
    script = (
        holds
        + "\nconst f = {x:0,y:0,width:600,height:300,rotation:42};"
        + "\nconst up = {x:0,y:0,width:600,height:300,rotation:0};"
        + "\nconst far = {minX:234,minY:195,maxX:394,maxY:315};"  # the note after the turn: centre 314,255
        + "\nconst out = {minX:900,minY:900,maxX:960,maxY:960};"
        + "\nconst inside = {minX:20,minY:20,maxX:100,maxY:100};"
        + "\nconsole.log(JSON.stringify([wbFrameHolds(f,far,300),wbFrameHolds(f,out,300),wbFrameHolds(up,inside,300),wbFrameHolds(up,far,300)]));"
    )
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert got == [True, False, True, False]
    assert "wbFrameHolds(frame, box, fb)" in _fn("wbFrameContents")
