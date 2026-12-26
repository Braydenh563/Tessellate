"""Source text: the functions are private to their files, so they are cut out and run in Node; only the finders'
"spent" check is read as words, since a walk that never pauses still gives the right place.

L-general-3600: the companion's search for a place is made in pieces, one a frame, to the same pick."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
PLACE = (JS / "avatars-place.js").read_text(encoding="utf-8")
STATE = (JS / "avatars-state.js").read_text(encoding="utf-8")

RUN = """
let now = 1000;
const performance = { now: () => now };
const nmbFollow = { scrollAt: 0 };
const frames = [];
const nameMarkBuddyMenuOpen = () => menu, nameMarkBuddyBehindCover = () => false;
let menu = false, queued = 0;
const nameMarkBuddyQueuePlace = () => { queued += 1; };
const buddy = { isConnected: true, matches: () => false };
const nmb = { pageAt: 0, movedAt: 7, budget: { cell: 12 }, cells: null, afterClean: (fn) => frames.push(fn),
  under: (x) => { reads += 1; now += 5; return "el" + x; },
  %(state)s };
let reads = 0;
%(place)s
const picks = [], tasks = [];
const choice = () => { nmb.cells = nmb.piece?.cells || new Map(); let sum = ""; for (let i = 0; i < 20; i++) sum += nmb.underCell(i * 12, 0); picks.push(sum.length); };
const timed = (fn) => { const t = now; fn(); tasks.push(now - t); };
timed(() => nameMarkBuddyInPieces(buddy, choice));
const during = %(during)s;
for (let i = 0; frames.length && i < 200; i++) { during(i); timed(frames.shift()); now += 16; }
console.log(JSON.stringify({ picks, reads, longest: Math.max(...tasks), pieces: tasks.length, queued }));
"""


def _run(during="() => {}"):
    if not shutil.which("node"):
        pytest.skip("node not installed")
    state = re.search(r"    underCell\(px, py\) \{.*?\n    \},\n.*?    spent\(\) \{.*?\n    \},\n", STATE, re.S).group(0)
    place = re.search(r"  const NMB_PIECE_MS = .*?\n  function nameMarkBuddyNextPiece.*?\n  \}\n", PLACE, re.S).group(0)
    out = subprocess.run(["node", "-e", RUN % {"state": state, "place": place, "during": during}], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(out.stdout)


def test_the_search_stops_when_its_piece_is_up_and_goes_on_from_there():
    got = _run()
    assert len(got["picks"]) == 1
    assert got["reads"] == 20, "a point read in one piece is not read again in the next"
    assert got["longest"] <= 20 and got["pieces"] >= 4


def test_a_page_that_never_holds_still_still_gets_its_answer():
    got = _run("() => { nmb.pageAt = now + 1; }")
    assert len(got["picks"]) == 1


def test_what_came_up_meanwhile_has_the_say():
    got = _run("() => { menu = true; }")
    assert got["picks"] == [] and got["queued"] == 1
    got = _run("() => { nmb.movedAt = 8; }")
    assert got["picks"] == [] and got["queued"] == 1


def test_the_companions_own_looks_choose_in_pieces():
    for name in ("nameMarkBuddyWordsMove", "nameMarkBuddyPerchGone", "nameMarkBuddyBeat"):
        body = re.search(rf"  function {name}\(.*?\n  \}}\n", PLACE, re.S).group(0)
        assert re.search(r"nameMarkBuddy(InPieces|NextPiece)\(buddy, \(\) =>", body), name
