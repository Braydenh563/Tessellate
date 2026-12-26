"""Source text: gcLabelText sits in a canvas closure and its pieces need the whole renderer, so the keyed memo is read as text.

L-graph-129: a note's name is worked out once for what it is made from. Profile of typing
'note 1' at 2,000 notes (1x, CDP sampling): gcLabelText 367 ms self over the keys, 30 ms a frame; with the
kept name 61 ms (the same names, room and cut every key).
"""

from __future__ import annotations

from pathlib import Path

OVERLAYS = (Path(__file__).resolve().parent.parent / "frontend/js/graph-canvas-overlays.js").read_text(encoding="utf-8")


def test_a_name_is_kept_for_every_input_it_is_made_from():
    start = OVERLAYS.index("function gcLabelText(")
    body = OVERLAYS[start : OVERLAYS.index("//: The trace overlay", start)]
    guard = "kept.s === s && kept.dup === s.dupTitles && kept.text === text && kept.cut0 === cut0 && kept.room === room && kept.pointed === pointed"
    assert guard in body
    assert "node._labelKept = { s, dup: s.dupTitles, text, cut0, room, pointed, out };" in body


def test_the_made_name_still_does_the_room_cut_the_tail_and_the_twin_date():
    made = OVERLAYS[OVERLAYS.index("const made = () => {") :][:1500]
    for part in ("gcLabelRoomCut(text, cut0, room)", "gcLabelTail(text, cut, limit, s)", "dupTwinKeys", "toLocaleDateString"):
        assert part in made
