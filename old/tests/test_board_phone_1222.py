"""Source text: a sheet opening, a tip and a media query need a served phone.

Audit b2 2026-12-22 on boards at 390, items 41 to 43. Measured against a
served build: the pen's tip stood clear of its bar and no tool tile was cut off
(both already fixed), but a tool's tip stayed up under the tools sheet and an
empty board named the `?` key on a touch screen."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]


def test_opening_the_tools_sheet_drops_the_tool_tip():
    """The tip sits over the dock, so it showed through the sheet's scrim."""
    sheet = frontend_text("whiteboard-toolsheet.js")
    body = sheet[sheet.index("function wbOpenToolsSheet()") : sheet.index("wbToolsSheetClose = openSheet(")]
    assert "wbFmtState.hints?.dropToolHints()" in body


def test_the_empty_board_names_no_key_on_a_touch_screen():
    """A phone has no `?` to press."""
    html = (ROOT / "frontend" / "surfaces" / "library.html").read_text(encoding="utf-8")
    assert 'An empty board.<span class="wb-cue-keys"> Press ? for keys and controls.</span>' in html
    css = (ROOT / "frontend" / "css" / "board-lazy.css").read_text(encoding="utf-8")
    rule = css[css.index("\n.wb-empty-cue {") :][:900]
    assert "@media (pointer: coarse) {\n  .wb-cue-keys {\n    display: none;" in rule


def test_only_a_bare_box_left_with_no_words_is_removed():
    """b2#43: T, a click and Escape left an empty dashed box on the board. An
    empty sticky is a note waiting for words, and a filled or connected box is
    a shape somebody made, so both stay."""
    js = frontend_text("whiteboard-undo.js")
    start = js.index("wbDropUndoEntry.blankBox = ")
    source = js[start : js.index("\n};\n", start) + 4]
    cases = """
    const out = (data, words, { active = false, to = null, id = 1, made = true } = {}) => {
      const el = { words }, d = { id, kind: "text", data };
      document.activeElement = active ? el : null;
      wbUndoStack = made ? [{ action: "create", kind: "object", id }] : [];
      const gone = wbDropUndoEntry.blankBox(d, el, to);
      return gone ? "gone" + wbUndoStack.length : "stays";
    };
    const chrome = { closest: () => ({}) }, canvas = { closest: () => null };
    console.log(JSON.stringify([
      out({}, " \\n"), out({}, "", { to: canvas }), out({ content: "was" }, "", { made: false }),
      out({}, "a"), out({ sticky: true }, ""), out({ bg: "#fff" }, ""),
      out({ border_color: "#000" }, ""), out({}, "", { id: 2 }),
      out({}, "", { active: true }), out({}, "", { to: chrome }),
    ]));
    """
    stubs = """
    const document = {}; let wbUndoStack = []; const wbCommitOpenEdit = {};
    const wbDropUndoEntry = (e) => { wbUndoStack.splice(wbUndoStack.lastIndexOf(e), 1); };
    const wbEditedText = (el) => el.words, wbEndTextEdit = () => {};
    const wbIsSticky = (d) => Boolean(d.data.sticky);
    const wbLinksTouching = (k, id) => (id === 2 ? [{}] : []);
    const wbDeleteObject = (d) => { wbUndoStack.push({ action: "delete", oldId: d.id }); };
    """
    run = subprocess.run(["node", "-e", stubs + source + cases], capture_output=True, text=True, check=True)
    #: An untouched new box leaves no step; a cleared one leaves its delete to Undo.
    assert json.loads(run.stdout) == ["gone0", "gone0", "gone1"] + ["stays"] * 7
    assert "wbDropUndoEntry.blankBox?.(d, this, event.relatedTarget)" in frontend_text("whiteboard-items.js")
