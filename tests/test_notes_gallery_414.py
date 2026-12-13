"""Source text: the packer's arithmetic runs under node here, but which file draws first, how the window's
writers hand the gallery their rows and the shared resize phase are load order and wiring a test of the
arithmetic cannot see, so those are read as text. Notes' Cards view is a gallery (L-ui-modernisation-414).

The owner, 2026-12-12: "should there be a new notes view which is more
masonry??", then "like the library view or smth ... a more gallery view
instead of stacked vertically". Decided then: no third view; Cards becomes the
gallery. Remade by the owner 2026-12-13: "the new notes layout changed from the
other note view, I wanted it as an additional view". So Cards is one column
again, the default, and the gallery is a third view (`gallery`). The column count is the list's own width against `CARD_MIN_REM`, the
cards are dealt row-major (group g to column g mod n, so the newest is top
left and reading runs left to right, the Library's "Cards in reading order"),
a reply thread is one group in its parent's column, and a card's column
follows from its place in the list alone, so nothing reshuffles when a card
grows or the list draws again (the dashboard's reshuffle, L-general-445).

The packer's arithmetic (`count`, `plan`) runs here under node; the measured
numbers are from `masonry414.js` against the running app (CHANGELOG).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
LATE = JS / "notes-list-view-late.js"
node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")

#: Loads the lazy file alone (it only defines things at load) and runs one job from argv.
RUNNER = r"""
const fs = require("fs"), vm = require("vm");
const ctx = { noteWindow: { heights: new Map(), items: null, list: null }, notesViewMode: "cards" };
vm.runInNewContext(fs.readFileSync(process.argv[1], "utf8"), ctx);
const m = ctx.noteWindow.masonry;
const job = JSON.parse(process.argv[2]);
const out = job.count ? job.count.map(([w, min, gap]) => m.count(w, min, gap)) : job.plans.map(([pieces, cols, gap]) => m.plan(pieces, cols, gap));
process.stdout.write(JSON.stringify(out));
"""

#: CARD_MIN_REM (17rem at 16px) and --space-3 (0.5rem) as the app computes them.
CARD_MIN, GAP = 272, 8


def _run(job: dict):
    done = subprocess.run(["node", "-e", RUNNER, str(LATE), json.dumps(job)], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def _plan(pieces, cols=4, gap=GAP):
    return _run({"plans": [[pieces, cols, gap]]})[0]


def _cards(heights, depths=None):
    depths = depths or [0] * len(heights)
    return [[[h, d]] for h, d in zip(heights, depths)]


@node
def test_the_column_count_is_the_lists_width_against_the_card_token():
    # The list's own width at each window, measured in the app (masonry414.js, THEME=dark):
    # 1162px at 2000 (the sidebar and the Connections column beside it), 1490 at 2000 with Connections shut,
    # 874 at 1200, 350 at 390 (a phone: one column, the plain list).
    widths = [1162, 1490, 874, 350]
    assert _run({"count": [[w, CARD_MIN, GAP] for w in widths]}) == [4, 5, 3, 1]
    # Unmeasured (a hidden tab is 0 wide) is no answer rather than one column.
    assert _run({"count": [[0, CARD_MIN, GAP]]}) == [0]


@node
def test_cards_are_dealt_row_major_so_the_newest_is_top_left():
    placed = _plan(_cards([117, 188, 140, 188, 90, 300, 120, 60]))
    assert [p["col"] for p in placed] == [1, 2, 3, 4, 1, 2, 3, 4]
    assert [p["top"] for p in placed[:4]] == [0, 0, 0, 0]
    # Each column packs its own cards with the gap between them, no row gaps.
    assert placed[4]["top"] == 117 + GAP and placed[5]["top"] == 188 + GAP


@node
def test_a_reply_thread_stays_together_in_its_parents_column():
    # Note, note with two replies (one nested), note: the replies are one group with their parent.
    placed = _plan(_cards([100, 160, 72, 72, 100], [0, 0, 1, 2, 0]), cols=3)
    assert [p["col"] for p in placed] == [1, 2, 2, 2, 3]
    assert placed[2]["top"] == 160 + GAP and placed[3]["top"] == 160 + 72 + 2 * GAP
    # A page that opens mid-thread starts a group of its own rather than borrowing column -1.
    assert _plan(_cards([72, 100], [1, 0]), cols=2)[0]["col"] == 1


@node
def test_the_same_list_is_placed_the_same_and_a_card_growing_moves_no_column():
    heights = [117, 188, 140, 188, 90, 300, 120, 60, 200, 80]
    first, again = _plan(_cards(heights)), _plan(_cards(heights))
    assert first == again
    # The first card's picture loads: 117 -> 417. Every column stays; only column 1 below it moves.
    grown = _plan(_cards([417, *heights[1:]]))
    assert [p["col"] for p in grown] == [p["col"] for p in first]
    moved = [i for i, (a, b) in enumerate(zip(first, grown)) if a["top"] != b["top"]]
    assert moved == [4, 8]


@node
def test_a_run_spans_its_notes_rows_and_the_cards_after_it_keep_their_places():
    heights = [117, 188, 140, 188, 90, 300, 120, 60, 200, 80]
    singles = _plan(_cards(heights))
    run = [[[h, 0] for h in heights[:6]]]
    folded = _plan(run + _cards(heights[6:]))
    assert folded[0] == {"col": 0, "top": 0, "h": max(p["top"] + p["h"] for p in singles[:6])}
    assert folded[1:] == singles[6:]


def test_the_list_draw_places_the_gallery_and_the_toggle_redraws():
    """Source text: call order inside renderEntries; the masonry414.js sweep measures the result."""
    view = (JS / "notes-list-view.js").read_text(encoding="utf-8")
    render = view[view.index("function renderEntries("):view.index("// --- note-list keyboard navigation")]
    # Set before the draw: the window measures its first rows at the width the view gives them.
    assert render.index("noteWindow.masonry?.sync(list);") < render.index("renderWindowed(")
    toggle = view[view.index("function setNotesViewMode("):]
    assert "renderEntries();" in toggle[:toggle.index("\n}\n")]


def test_the_gallery_is_dealt_by_script_never_css_columns_or_dense_packing():
    """Source text: the absence of CSS columns and dense packing is a property of the code, not of one layout."""
    late = LATE.read_text(encoding="utf-8")
    packer = late[late.index("noteWindow.masonry = "):]
    assert "group % cols" in packer
    assert not re.search(r"\bcolumns?(Count|Width)?\b\s*[:=]|dense", packer)
    view = (JS / "notes-list-view.js").read_text(encoding="utf-8")
    assert "const CARD_MIN_REM = 17;" in view
    assert "CARD_MIN_REM * " in packer and "CARD_MIN_REM * rem" in (JS / "library-doc-types.js").read_text(encoding="utf-8")


def test_row_window_re_cuts_a_spacer_by_its_height_alone():
    """Source text: a cssText rewrite drops styles only under a gallery, which the node harness does not draw."""
    # A cssText rewrite dropped the gallery's grid-row and grid-column off every re-cut spacer.
    source = (JS / "row-window.js").read_text(encoding="utf-8")
    retune = source[source.index("function rowWindowRetune("):source.index("function rowWindowQueue(")]
    assert "cssText" not in retune and "el.style.height =" in retune


def test_the_gallery_measures_in_the_one_resize_phase():
    """Source text: which observer a file uses, and who calls `changed()`, is wiring a layout cannot show."""
    # DESIGN.md's recipe index: never a ResizeObserver of a file's own; a job in prefs.js's phase.
    late = LATE.read_text(encoding="utf-8")
    packer = late[late.index("noteWindow.masonry = "):]
    assert "new ResizeObserver" not in packer
    assert "observeSize(el, cardJob)" in packer and "observeSize(state.box, widthJob)" in packer
    assert "observeSize.stop(el, cardJob)" in packer
    # No observer of the list's own (a wake source): the list's writers call `changed()` instead.
    assert "MutationObserver" not in packer and "requestAnimationFrame" not in packer
    notes = (JS / "notes-list.js").read_text(encoding="utf-8")
    windowed = notes[notes.index("function renderWindowed("):]
    windowed = windowed[:windowed.index("\n}\n")]
    assert windowed.count("noteWindow.masonry?.changed();") == 4
    assert "noteWindow.masonry?.changed();" in (JS / "quick-note.js").read_text(encoding="utf-8")
    reorder = (JS / "obj-reorder.js").read_text(encoding="utf-8")
    assert "moved: () => noteWindow.masonry?.changed()" in reorder and reorder.count("moved?.();") == 3


STOP = r"""
const seen = [];
globalThis.requestAnimationFrame = () => 0;
globalThis.window = { addEventListener() {} };
globalThis.ResizeObserver = class { constructor() {} observe(el) { seen.push("o" + el.id); } unobserve(el) { seen.push("u" + el.id); } };
const { observeSize } = new Function(SRC + "; return { observeSize };")();
const a = { id: "a" };
const one = { write() {} }, two = { write() {} };
observeSize(a, one);
observeSize(a, two);
seen.length = 0;
observeSize.stop(a, one);
const kept = seen.splice(0);
observeSize.stop(a, two);
observeSize.stop(a, two);
process.stdout.write(JSON.stringify({ kept, gone: seen }));
"""


@node
def test_a_box_let_go_by_its_last_job_is_unobserved():
    from tests.test_resize_phase_396 import _phase_source

    script = "const SRC = " + json.dumps(_phase_source()) + ";\n" + STOP
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert run.returncode == 0, run.stderr
    got = json.loads(run.stdout)
    assert got == {"kept": [], "gone": ["ua"]}


def test_the_arrow_keys_walk_the_gallery_across_and_down_a_column():
    """Source text: the key handler needs the whole app; the sweep presses the keys at 2000 and 390."""
    # Measured at 2000: Right from the newest went nowhere while the handler's key list left Left and Right out.
    wire = (JS / "notes-wire.js").read_text(encoding="utf-8")
    handler = wire[wire.index("function initEntryListKeyboardNav("):]
    gate = handler[: handler.index("if (event.target.closest('.action-menu")]
    assert '"ArrowLeft"' in gate and '"ArrowRight"' in gate and '#entry-list > li' in gate
    branch = handler[handler.index("noteWindow.masonry?.colOf(current)"):]
    assert "[col, 0].includes(noteWindow.masonry.colOf(items[at]))" in branch[: branch.index("\n    }\n")]


def test_the_gallery_is_a_third_view_and_cards_stays_one_column():
    """The owner 2026-12-13: "I wanted it as an additional view". Source text: the switcher's buttons, the stored
    choice and which view asks the packer for columns; masonry414.js measures Cards at one column."""
    view = (JS / "notes-list-view.js").read_text(encoding="utf-8")
    # Cards stays the default for a profile that never touched the toggle, and a stored gallery is kept.
    assert '["rows", "gallery"].includes(prefs.get("notesViewMode", null)) ? prefs.get("notesViewMode", null) : "cards"' in view
    assert 'notesViewMode = ["rows", "gallery"].includes(mode) ? mode : "cards";' in view
    late = LATE.read_text(encoding="utf-8")
    assert 'notesViewMode === "gallery" ? state.fit : 1' in late
    assert 'notesViewMode === "cards" ? state.fit' not in late
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    seg = html[html.index('class="seg notes-view-toggle"'):]
    seg = seg[:seg.index("</div>")]
    assert seg.index('id="notes-view-rows"') < seg.index('id="notes-view-cards"') < seg.index('id="notes-view-gallery"')
