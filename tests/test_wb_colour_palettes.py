"""The colour popover lists the notebook's saved palettes (WHITEBOARD_PLAN, "Placed
from INBOX, 2026-11-01", item 3): "Save these colours as a palette" put them in the
Library, but the picker that colours a shape never showed them. One row of swatches
per palette, under the board's colours."""

import json
import subprocess
from pathlib import Path

from tests._app_js import frontend_text, shared_js

ROOT = Path(__file__).resolve().parents[1]
FMT = frontend_text("whiteboard-format.js")


def _kit_function(name: str) -> str:
    start = FMT.index(f"  function {name}(")
    depth, i = 0, FMT.index("{", start)
    while True:
        depth += FMT[i] == "{"
        depth -= FMT[i] == "}"
        i += 1
        if depth == 0:
            return FMT[start:i]


def test_saved_palettes_are_cleaned_before_they_are_shown():
    script = "\n".join([
        shared_js(),
        _kit_function("wbColourPaletteList"),
        """
const entries = [
  { kind: "palette", name: "Autumn", payload: { colours: ["#AA5500", "#aa5500", "#112233", "red", 7] } },
  { kind: "palette", name: "Empty", payload: { colours: [] } },
  { kind: "element", name: "Not one", payload: { colours: ["#000000"] } },
  { kind: "palette", name: "", payload: { colours: ["#abcdef"] } },
  ...Array.from({ length: 12 }, (_, i) => ({ kind: "palette", name: "P" + i, payload: { colours: ["#00000" + (i % 10)] } })),
];
console.log(JSON.stringify(wbColourPaletteList(entries)));
""",
    ])
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout)
    # Only palettes, only real hex colours, lower-cased and de-duplicated; none empty; at most eight rows.
    assert out[0] == {"name": "Autumn", "colours": ["#aa5500", "#112233"]}
    assert out[1] == {"name": "Palette", "colours": ["#abcdef"]}
    assert all(row["colours"] for row in out) and len(out) == 8


def test_the_popover_shows_them_under_the_board_colours():
    open_menu = FMT[FMT.index("async function wbOpenColourMenu"):]
    picker = frontend_text("colour-picker.js")
    assert picker.index('section("Colours")') < picker.index("extras.palettes(") < picker.index("extras.bottom || []")
    assert "palettes: " in open_menu and "wbColour.palettes" in open_menu
    # The library index is fetched on demand, never at load, and without drawing the Library panel.
    assert 'apiJson("/board-library")' in _kit_function("wbColourPalettes")


def test_draw_io_seed_sets_follow_the_saved_palettes():
    start = FMT.index("  const SEEDS = {")
    script = FMT[start : FMT.index("\n  };", start) + 5] + "\nconsole.log(JSON.stringify(SEEDS))"
    seeds = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout)
    sets = {name: value.split(" ") for name, value in seeds.items()}
    # draw.io's 24 preset colours and a 40-colour grid; each a real hex of six characters, no repeats.
    assert len(sets["Preset colours"]) == 24 and len(sets["More colours"]) == 40
    for colours in sets.values():
        assert len(set(colours)) == len(colours) and all(len(c) == 6 and int(c, 16) >= 0 for c in colours)
    assert ".then(() => seeds(box, pick, current))" in _kit_function("wbColourPalettes")


def test_late_rows_and_the_eyedropper_row_re_place_the_popover_by_the_shared_helper():
    # L-mindmap-30: the 64 seed swatches land after the popover is placed and the
    # "Take a shape's border" row appears with the eyedropper. Both nudged or left
    # the box: it ran 30px under the status bar at 1280x752. `placeEscapedMenu`
    # caps to the room beside the opener and scrolls inside, so both ask it.
    seeds = _kit_function("seeds")
    assert "ColourPicker.place()" in seeds
    assert "placeEscapedMenu(menu, opener)" in frontend_text("colour-picker.js")
    assert "menu.style.top" not in seeds
    menu_js = frontend_text("whiteboard-format-colour-menu.js")
    start = menu_js[menu_js.index("function wbStartEyedrop"):]
    assert "ColourPicker.place()" in start[: start.index("function wbStopEyedrop")]
