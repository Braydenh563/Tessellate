"""Source text: the wiring from each field to the picker shows only in a browser (ui-sweeps/colourpicks.js drives it); the arithmetic runs in node.

L-ui-modernisation-8501, first half: one colour control for the whole app
(`js/colour-picker.js`, the `colourPicker` bundle). Every `input[type="color"]`
opens it by one delegated listener, so no field calls the native dialog; the
swatch rows gain "More colours" where a hex can be kept; the quick sketch's own
picker and the settings accent offer are gone. Node runs the arithmetic.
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
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _read(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def _slice(source: str, start: str, end: str) -> str:
    at = source.index(start)
    return source[at : source.index(end, at)]


def run_picker(body: str):
    """`body` (an expression over `P`, the module) evaluated by node."""
    prefs, settings = _read("prefs.js"), _read("settings.js")
    code = "\n".join(
        [
            #: A canvas that knows no names: enough for every form written out in digits.
            "const window = {}; const document = { documentElement: { dataset: {} },"
            + " createElement: () => ({ getContext: () => ({ get fillStyle() { return '#000001'; }, set fillStyle(v) {} }) }) };",
            "const prefs = { json: (k, d) => d, set() {}, remove() {} };",
            _slice(prefs, "function hexRgb(", "\n\n//: key ->"),
            _slice(settings, "function hexToHsl(", "// A user-chosen accent overrides"),
            _read("colour-picker.js"),
            f"const P = window.ColourPicker; process.stdout.write(JSON.stringify({body}));",
        ]
    )
    proc = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=60, check=False)
    assert proc.returncode == 0, proc.stderr[-1500:]
    return json.loads(proc.stdout)


# --- the arithmetic -----------------------------------------------------------

#: Two hundred colours, the same every run.
_RANDOM = "Array.from({length: 200}, (_, i) => '#' + ((i * 2654435761) % 16777216).toString(16).padStart(6, '0'))"


@needs_node
@pytest.mark.parametrize(("kind", "mode", "showing", "low"), [("mark", "both", "light", 3), ("words", None, "light", 4.5), ("words", None, "dark", 4.5)])
def test_the_offered_shade_reads_keeps_the_hue_and_moves_least(kind: str, mode: str | None, showing: str, low: float) -> None:
    judge = json.dumps({"kind": kind, "mode": mode})
    got = run_picker(
        f"""(() => {{
      const out = [];
      for (const c of {_RANDOM}) {{
        const bad = P.judged(c, {judge}, '{showing}');
        if (!bad) continue;
        const grounds = bad.modes.length > 1 ? ['#ffffff', '#1d212e'] : [('{mode}' === 'both' ? (bad.modes[0] === 'dark' ? '#1d212e' : '#ffffff') : ('{showing}' === 'dark' ? '#1d212e' : '#ffffff'))];
        const all = '{mode}' === 'both' ? ['#ffffff', '#1d212e'] : grounds;
        if (!bad.shade) {{ out.push({{ c, none: true }}); continue; }}
        const [h, s, l] = hexToHsl(c);
        let best = 999;
        for (let t = 0; t <= 100; t += 0.25) if (all.every((g) => hexRatio(hslToHex(h, s, t), g) >= {low})) best = Math.min(best, Math.abs(t - l));
        const [h2, , l2] = hexToHsl(bad.shade);
        out.push({{ c, ratio: Math.min(...all.map((g) => hexRatio(bad.shade, g))), moved: Math.abs(l2 - l), best,
          hue: s > 20 && l2 > 8 && l2 < 92 ? Math.min(Math.abs(h2 - h), 360 - Math.abs(h2 - h)) : 0 }});
      }}
      return out;
    }})()"""
    )
    assert len(got) > 20, "the sample must include colours that do not read"
    for row in got:
        assert not row.get("none"), row
        assert row["ratio"] >= low, row
        assert row["moved"] <= row["best"] + 1.5, row
        assert row["hue"] <= 6, row


@needs_node
def test_what_reads_is_left_alone_and_both_modes_are_named() -> None:
    assert run_picker("P.judged('#1f2430', {kind: 'words'}, 'light')") is None
    bad = run_picker("P.judged('#ffffff', {kind: 'mark', mode: 'both'}, 'light')")
    assert bad["modes"] == ["light"] and bad["min"] == 3


@needs_node
def test_hsv_gives_back_the_colour_it_was_given() -> None:
    for colour in ["#000000", "#ffffff", "#ef4444", "#12ab9f", "#7f7f80", "#0000ff", "#fde047"]:
        assert run_picker(f"P.fromHsv(P.toHsv('{colour}'))") == colour


# --- one control --------------------------------------------------------------


def test_one_delegated_listener_opens_it_for_every_colour_field() -> None:
    lazy = _read("lazy-entries.js")
    assert 'colourPicker: ["/css/colour-picker-lazy.css", "/js/colour-picker.js"]' in lazy
    assert """matches?.('input[type="color"]')""" in lazy and "dataset.native" not in lazy and "ColourPicker.forField(field)" in lazy


def test_the_native_dialog_is_only_the_fallback() -> None:
    """`showPicker` skips the click the delegate answers: it may only follow a bundle that did not load."""
    users = {p.name: p.read_text(encoding="utf-8").count("showPicker()") for p in JS.glob("*.js")}
    users = {name: n for name, n in users.items() if n}
    assert users == {"lazy-entries.js": 1, "whiteboard-format-colour-menu.js": 1}, users
    for name in users:
        source = _read(name)
        before = source[: source.index("showPicker()")][-200:]
        assert 'ensureModule("colourPicker")' in before and "dataset.native" not in source, name


def test_there_is_one_saturation_and_brightness_area() -> None:
    holders = sorted(p.name for p in JS.glob("*.js") if "Saturation and brightness" in p.read_text(encoding="utf-8"))
    assert holders == ["colour-picker.js"]
    assert "buildPicker" not in _read("sketch-colour.js") and "buildPicker" not in _read("sketch-pad.js")


def test_the_accent_offer_row_is_gone() -> None:
    for name in ("surfaces/settings.html", "index.html", "css/02-chat-graph.css"):
        assert "accent-offer" not in (ROOT / "frontend" / name).read_text(encoding="utf-8"), name


@pytest.mark.parametrize("name", ["category-look.js", "note-properties.js", "documents-props.js", "diagram-style.js", "diagram-kinds.js"])
def test_the_swatch_rows_that_can_keep_a_hex_offer_any_colour(name: str) -> None:
    assert "custom: true" in _read(name), name


def test_more_colours_opens_it_and_arriving_there_chooses_nothing() -> None:
    body = _slice(_read("categories-panel.js"), "function moreColoursButton(", "// ---- from notes-list.js")
    assert '"More colours"' in body and "ColourPicker.open(more" in body and "swatch-more" in body
    assert "keys[to] !== undefined" in body


def test_highlight_colours_are_swatches_that_write_the_same_words() -> None:
    source = _read("selection-popup.js")
    assert "only: (c) => wrapFieldSelection(field, `==${c}|`" in source
    for colour in ("green", "blue", "pink", "purple", "orange"):
        assert f"{colour}: " in source


def test_skin_and_hair_colour_are_the_real_tones() -> None:
    source = _read("companion-settings.js")
    assert "nameMarkToneRow(" in source and "swatchPicker({" in source and "dataset.part = key" in source
    lines = _read("avatars-lines.js")
    assert "K.NM_CHAR_HAIR_TONES" in lines and "K.NM_CHAR_SKINS" in lines


def test_recent_colours_are_eight_under_one_key_shared_by_the_app() -> None:
    source = _read("colour-picker.js")
    assert re.search(r"RECENT_MAX\s*=\s*8\b", source) and '"colour-recent"' in source
    assert "wb-recent-colours" in source, "the board's own list is carried over"
    assert "wb-recent-colours" not in _read("whiteboard-format-colour.js")
