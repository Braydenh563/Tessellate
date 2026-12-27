"""The Connections column can be resized (INBOX 1443, owner 2026-10-29).

The grip is the side panel's own since L-general-5701 (`pageAside.resize`, page-aside.js: one for the three pages), so
its clamp and key maths run in node from there; the rest
are source checks, since a drag needs a pointer (measured with Playwright,
numbers in the commit).
"""

from __future__ import annotations

from tests._design import design_text
from tests._help_text import help_more_text
from tests._js_scope import unwrapped_copy
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPY = ROOT / "frontend" / "js" / "notes-rail-spy.js"
SHEET = ROOT / "frontend" / "css" / "page-aside-lazy.css"
ASIDE = unwrapped_copy(ROOT / "frontend" / "js" / "page-aside.js")

node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not available")

HARNESS = r"""
const vm = require("node:vm");
const fs = require("node:fs");
const ctx = { Math, Number, Set, window: { matchMedia: () => ({ matches: false }) } };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + "\n;globalThis.api = { asideClamp, asideKeyWidth };", ctx);
const a = ctx.api;
console.log(JSON.stringify({
  low: a.asideClamp(10, 900, 560),
  high: a.asideClamp(5000, 900, 560),
  mid: a.asideClamp(333.4, 900, 560),
  roomBound: a.asideClamp(500, 380, 560),
  roomBelowMin: a.asideClamp(500, 100, 560),
  left: a.asideKeyWidth("ArrowLeft", 300),
  right: a.asideKeyWidth("ArrowRight", 300),
  home: a.asideKeyWidth("Home", 300),
  other: a.asideKeyWidth("a", 300) === undefined,
}));
"""


@node
def test_clamp_and_keys_run_in_node() -> None:
    out = json.loads(subprocess.run(["node", "-e", HARNESS, str(ASIDE)], capture_output=True, text=True, check=True).stdout)
    assert out["low"] == 240 and out["high"] == 560 and out["mid"] == 333
    assert out["roomBound"] == 380, "the list keeps its reading width"
    assert out["roomBelowMin"] == 240
    assert (out["left"], out["right"]) == (316, 284), "the handle is on the left edge: left widens, 16px a press"
    assert out["home"] is None and out["other"] is True


def test_the_handle_is_a_keyboard_reachable_separator_on_fine_pointers_only() -> None:
    js = ASIDE.read_text(encoding="utf-8")
    assert 'setAttribute("role", "separator")' in js and 'setAttribute("tabindex", "0")' in js
    assert "(pointer: fine) and (min-width: 600px)" in js
    assert "prefs.set(key, String(px))" in js and "catch" in js, "kept per device, storage may be blocked"
    # The pointer capture moved into the shared drag helper with INBOX 1921 (q):
    # the rail hands it the pointerdown (tests/test_lag_diagram_reads_1766.py pins the capture).
    assert "trackSeparatorValue.drag(" in js and "null, event)" in js
    assert "ResizeObserver" not in js.split("function resize(")[1]
    assert 'pageAside.resize($("notes-rail"), { key: "notesRailWidth"' in SPY.read_text(encoding="utf-8")


def test_the_width_is_the_grid_track_and_the_handle_follows_the_rail() -> None:
    css = (ROOT / "frontend" / "css" / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    assert "grid-auto-columns: clamp(17rem, 21vw, 20rem)" in css, "the stylesheet's own width is what Home restores"
    js = ASIDE.read_text(encoding="utf-8")
    assert "layout.style.gridAutoColumns" in js and "gridArea" in js
    # The stylesheet says it once (L-general-12852): a flag of its own, set late, left the handle and an empty track.
    assert "[hidden] + .notes-rail-resize {\n  display: none;" in SHEET.read_text(encoding="utf-8"), "no handle without the rail"
    assert "panel.after(handle);" in js and "handle.hidden" not in js + SPY.read_text(encoding="utf-8")


def test_the_recipe_and_the_guide_say_it() -> None:
    design = design_text()
    assert "`notesRailResize`" in design and "INBOX 1443" in design
    topics = help_more_text()
    assert "Drag its left edge" in topics and "Home puts it back" in topics
    # A card is a sentence and four short rows since 2026-12-22 (docs/DESIGN.md, Words); the Guide says the rest.
