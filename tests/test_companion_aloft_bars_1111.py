"""INBOX 1111: a glide to a new perch no longer draws the companion over the top bar (390 wide).

Reproduced at 390x844 on the Notes list (Atlas perched on a card, the list scrolled 300px): the shutter had the
figure cut under the bar at rest, the move to a new perch lifted every clip (`nameMarkBuddyAloft`, INBOX 1463) and the
glide began from where the figure was: 15 rows of its tail drawn over the bar (pixel diff of the bar's strip,
companion hidden vs shown, 12 of 12 paused steps of the first 264ms of the glide; 2 to 3 of 3 scrolls). The lift now
clips the band at the bars' edges when the move is between two perches in a panel (`cut`); an entrance, a move from or
to a bar, and a flight stay whole. Riding in the area's content (L-general-173), a move between two perches of the
area it rides stays in it, clipped by the area inside the bars, and only a lift out of it is cut at the bars.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

from pathlib import Path

import pytest
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
AV = frontend_text("avatars.js")
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _fn(name: str) -> str:
    start = AV.index(f"function {name}(")
    return AV[start : AV.index("\n}\n", start) + 2]


def _node(script: str):
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


CUT = re.search(r"^nameMarkBuddyAloft\.cut = .*;$", AV, re.M).group(0)


@needs_node
def test_the_cut_is_the_bars_edges_in_the_bands_own_px() -> None:
    # The measured ride at 390x844: the list's top at 110, scrolled 300, so the lifted band's corner is at -190; the top
    # bar's bottom edge at 57.78 (58 whole), the phone's dock at 800.
    out = _node(
        "const nameMarkBuddyAloft = {};\n"
        + CUT
        + "\nprocess.stdout.write(JSON.stringify(nameMarkBuddyAloft.cut({ barLo: 58, barHi: 800 }, -190)));"
    )
    assert out == "inset(248px -9999px -990px -9999px)", "from the bar's bottom (248px under the band's corner) to the dock's top (990px under it)"


@needs_node
def test_a_move_between_two_perches_keeps_the_lift_but_clips_at_the_bars_and_landing_clears_both() -> None:
    script = (
        _fn("nameMarkBuddyAloft")
        + r"""
const run = (cut, where) => {
  const area = { name: "area" };
  const html = { name: "html" };
  const band = { style: { clipPath: "x" }, parentNode: where === "in" ? area : html };
  const listeners = {};
  const anim = { playState: "running", addEventListener: (k, f) => { listeners[k] = f; } };
  const lodged = [];
  globalThis.nameMarkBuddyLodge = () => lodged.push(nmb.aloft);
  // Whole at rest is asked on landing (tests/test_companion_stacking.py); here a perch the area cuts nothing of.
  globalThis.nameMarkBuddyRestsWhole = () => false;
  let rests = 0;
  // Off a bar perch the rest clip is none (tests/test_companion_rest_bars_1111.py), so landing leaves the band unclipped.
  nameMarkBuddyAloft.rest = () => { rests += 1; };
  globalThis.nmb = { band, anim, aloft: "", ride: where === "off" ? null : { el: area, barLo: 58, barHi: 800 } };
  nameMarkBuddyAloft(cut);
  const aloft = { aloft: nmb.aloft, lodged: [...lodged], clip: band.style.clipPath };
  listeners.finish?.();
  return { aloft, landed: { aloft: nmb.aloft, lodged, rests } };
};
process.stdout.write(JSON.stringify({ cut: run(true, "out"), inside: run(true, "in"), whole: run(false, "in"), off: run(false, "off") }));
"""
    )
    out = _node(script)
    # Lifted out of the area it rides, cut at the bars (`nameMarkBuddyLodge` writes the clip); landed, back in and the cut gone.
    assert out["cut"]["aloft"]["aloft"] == "cut" and out["cut"]["aloft"]["lodged"] == ["cut"]
    assert out["cut"]["landed"] == {"aloft": "", "lodged": ["cut", ""], "rests": 1}, "landing puts the ride's own clip back and drops the cut"
    # Between two perches of the area it is already in: it stays there, the area clipping it inside the bars.
    assert out["inside"]["aloft"] == {"aloft": "", "lodged": [], "clip": "x"}
    # An entrance stays whole in the air (INBOX 1463), lifted out of the area too.
    assert out["whole"]["aloft"]["aloft"] == "whole" and out["whole"]["aloft"]["lodged"] == ["whole"]
    assert out["off"]["aloft"]["clip"] == "" and out["off"]["aloft"]["lodged"] == [], "off a ride the rest clip comes off for the move"
    assert out["off"]["landed"]["rests"] == 1


def test_only_a_move_between_perches_in_a_panel_asks_for_the_cut() -> None:
    move = _fn("nameMarkBuddyMoveTo")
    assert "const fromKind = nmb.perch;" in move, "where it came from is read before the move sets its own perch"
    assert 'const overBars = ["bar", "hang", "dock", "corner", "pinned"];' in move
    assert "nameMarkBuddyAloft(!overBars.includes(spot.kind) && !overBars.includes(fromKind));" in move
    assert move.index("const fromKind = nmb.perch;") < move.index("nmb.perch = spot.kind"), "before it is overwritten"
    appear = _fn("nameMarkBuddyAppear")
    assert "nameMarkBuddyAloft();" in appear, "the entrance from above the window is drawn whole (tests/test_companion_fall_split_1463.py)"


def test_the_bars_edges_are_whole_pixels_and_follow_the_band() -> None:
    ride = _fn("nameMarkBuddyRideBox")
    # A cut on 57.78 left a row of the figure over the bar's last pixel (measured: 1 to 74 px a step).
    assert "r.barLo = bars.top ? Math.ceil(bars.top.bottom) : 0;" in ride
    assert "r.barHi = bars.bottom ? Math.floor(bars.bottom.top) : innerHeight;" in ride
    # A band that moves in the air keeps its cut on the bars: where it is put, and with each scroll of its area.
    lodge = _fn("nameMarkBuddyLodge")
    assert 'band.style.clipPath = nmb.aloft === "cut" ? nameMarkBuddyAloft.cut(r, top) : "";' in lodge
    listener = AV[AV.index("if (nmb.ride && target === nmb.ride.el) {") :]
    listener = listener[: listener.index("return;")]
    assert 'if (nmb.aloft === "cut") band.style.clipPath = nameMarkBuddyAloft.cut(nmb.ride, top);' in listener
