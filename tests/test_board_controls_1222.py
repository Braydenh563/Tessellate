"""One place for each board control (WHITEBOARD_PLAN, 2026-12-22).

The owner, over a picture of the board's View menu: "I think all of the menus and controls and features and abilities
on the whiteboard need a bit of an audit, expansion, and upgrade/redesign/rearrange." The look was judged in a browser
at 390, 1024, 1440 and 2000; what is held here is what each control does and that it is there once."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from tests._app_js import frontend_text, index_html_text

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"
CSS = ROOT / "frontend" / "css"


def _src(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def _look(script: str) -> dict:
    """The kit's own functions, run against a board that is a class list and a prefs table."""
    src = _src("whiteboard-hints.js")
    look = src[src.index("  function look() {") : src.index("  wbFmtState.look = look();")]
    out = subprocess.run(
        ["node", "-e", f"""
const classes = new Set(); const log = []; const saved = {{}}; let type = "none";
const host = {{ classList: {{ contains: (c) => classes.has(c), toggle: (c, on) => (on ? classes.add(c) : classes.delete(c)) }} }};
const exit = {{ hidden: true, classList: {{ toggle: (c, on) => {{ exit.hidden = on; }} }} }};
const document = {{ getElementById: (id) => (id === "library-view-whiteboard" ? host : exit) }};
const window = {{ currentBoardId: null }};
const prefs = {{ get: (k, d) => saved[k] ?? d }};
const wbGridType = () => type, wbSetSelectValue = (id, v) => {{ type = v; }}, wbAnnounce = (t) => log.push(t);
const wbFormatClose = () => log.push("format closed"), wbInstances = {{ container: () => null }};
const toast = (t) => log.push(t), refreshBoardList = async () => log.push("list");
const openWhiteboardBoard = async (id) => log.push("open " + id), wbBinBoard = (id, bin) => log.push((bin ? "bin " : "restore ") + id);
const apiJson = async () => ({{ id: 9, title: "Copy" }}); let undo, redo;
const pushUndo = (label, back, again) => {{ undo = back; redo = again; }};
const clearWbSelection = () => log.push("nothing selected"), wbFormatOpen = () => log.push("format open");
{look}
const kit = look();
(async () => {{ {script} }})();
"""],
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_the_grid_switch_brings_back_the_last_pattern():
    got = _look("""kit.grid(); const first = type; kit.grid(); const off = type; saved["wb-grid-last"] = "lines"; kit.grid();
console.log(JSON.stringify({ first, off, last: type }));""")
    assert got == {"first": "dots", "off": "none", "last": "lines"}


def test_only_the_board_hides_everything_and_always_shows_the_way_back():
    got = _look("""kit.only(); const on = [classes.has("wb-only-board"), exit.hidden]; kit.only();
console.log(JSON.stringify({ on, off: [classes.has("wb-only-board"), exit.hidden], closed: log.includes("format closed") }));""")
    assert got == {"on": [True, False], "off": [False, True], "closed": True}
    lazy = (CSS / "board-lazy.css").read_text(encoding="utf-8") + (CSS / "library-lazy.css").read_text(encoding="utf-8")
    assert ".wb-only-board" in lazy


def test_a_copy_of_the_open_board_undoes_to_the_bin_and_redoes_out_of_it():
    got = _look("""window.currentBoardId = 4; await kit.duplicate(); undo(); redo(); console.log(JSON.stringify(log.filter((l) => /^(open|bin|restore)/.test(l))));""")
    assert got == ["open 9", "bin 9", "restore 9"]


def test_the_gallerys_copy_undoes_the_same_way():
    """Undo and redo were swapped: undoing a copy restored a board that was not binned, and did nothing."""
    rule = re.search(r"pushUndo\(`Copied \"\$\{board\.title\}\"`, (.*)\);", _src("boards-gallery.js")).group(1)
    assert rule == "() => wbBinBoard(copy.id, true), () => wbBinBoard(copy.id, false)"
    bin_board = frontend_text("whiteboard.js") + _src("boards-gallery.js")
    assert re.search(r"function wbBinBoard\(\w+, \w+", bin_board)


def test_no_board_control_is_in_two_menus():
    """Zoom, Present, Find, Outline and the library each had a second copy in View."""
    html = index_html_text()
    for ident in ("wb-panel-search", "wb-panel-outline", "wb-panel-library", "wb-zoom-actual"):
        assert f'id="{ident}"' not in html, ident
    bar = html[html.index('id="wb-insert-menu"') : html.index('id="wb-present-menu"')]
    commands = re.findall(r'data-wb-cmd="([\w-]+)"', bar)
    assert sorted({c for c in commands if commands.count(c) > 1}) == []


def test_a_reference_card_is_a_plain_card_on_a_board():
    """The owner's picture: a blue outline and a 4px side stripe, which on a map say a topic's branch and on a board
    said nothing."""
    assert 'el.classed("wb-ref-card", d.kind !== "topic" && !wbIsMap())' in _src("whiteboard-map-node.js")
    rule = (CSS / "board-lazy.css").read_text(encoding="utf-8")
    rule = rule[rule.index('.wb-map-node.wb-ref-card:not([data-shape="none"]) {') :]
    assert "border: 1px solid var(--border);" in rule[: rule.index("}")]


def test_the_format_panel_is_as_tall_as_what_it_holds():
    """A map's settings left 80px of empty card above the grip at the panel's foot."""
    css = (CSS / "library-lazy.css").read_text(encoding="utf-8")
    rule = css[css.index("\n.wb-format {") :]
    rule = rule[: rule.index("}")]
    assert "max-height: calc(100% - 0.5rem - var(--wb-h-topbar) - var(--space-3) - var(--wb-fmt-foot));" in rule
    assert "  height:" not in rule and "bottom:" not in rule


def test_a_previews_words_are_inked_for_the_block_they_stand_on():
    """In dark mode the words were the theme's light ink on a yellow sticky: a later rule of the same weight won."""
    themes = (CSS / "05-sidebars-themes.css").read_text(encoding="utf-8")
    for side in ("light", "dark"):
        assert f".board-minimap-label.board-minimap-label-{side} {{" in themes
