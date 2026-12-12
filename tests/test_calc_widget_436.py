"""Source text: the keypad, the widget sizing and the Guide are JS, CSS and help strings; no browser runs in pytest (the measured boxes are in the CHANGELOG).

The dashboard's Calculator widget, five owner points (L-general-436, the owner 2026-12-12, with a screenshot).

(1) no backspace key on the pad; (2) the = key did nothing you could see; (3) the widget was too short, so with
the pad open the entry scrolled out of sight inside it; (4) its Units tab duplicated the Convert widget;
(5) "-15 km to miles" was answered without a word. Browser numbers (the entry's box with the pad open at 1440 and
390) are in the CHANGELOG line; these hold what a file and the API can say. Written before the code.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests import _js_scope
from tests._app_js import app_js_text, frontend_text
from tests.test_calc_panel_1102 import KIT, _failed, _node

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "frontend" / "css"
PANES = _js_scope.unwrapped(frontend_text("reply-calc-panes.js"))
DASH = frontend_text("dashboard.js")
HELP = re.sub(r"\"\s*\n\s*\"", "", (ROOT / "src" / "tessellate" / "ai" / "help_topics_more.py").read_text(encoding="utf-8"))


def _keys() -> list[tuple[str, str]]:
    block = KIT.split("const REPLY_CALC_KEYS = [", 1)[1].split("];", 1)[0]
    return re.findall(r'\["([^"]+)", "([^"]+)"\]', block)


def _function(text: str, name: str) -> str:
    start = text.index(f"function {name}(")
    depth, i = 0, text.index("{", text.index(")", start))
    while True:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
        if depth == 0:
            return text[start:i]


# --- (1) a backspace key --------------------------------------------------------------------------------------


def test_the_pad_has_a_backspace_key_and_stays_four_by_five() -> None:
    keys = _keys()
    assert ("ph:backspace", "back") in keys
    assert len(keys) == 20, "four columns, five rows: the arrows walk it in fours"
    names = KIT.split("const REPLY_CALC_NAMES = {", 1)[1].split("};", 1)[0]
    assert 'back: "Delete the last character"' in names
    assert {act for _face, act in keys} >= {"clear", "equals", "%", ".", "+", "-", "*", "/"} | set("0123456789")


def test_backspace_deletes_one_character_or_the_selection(tmp_path: Path) -> None:
    source = _function(PANES, "replyCalcEdit")
    driver = """
const box = (value, start, end = start) => ({ value, selectionStart: start, selectionEnd: end,
  setRangeText(text, a, b) { this.value = this.value.slice(0, a) + text + this.value.slice(b); this.selectionStart = this.selectionEnd = a + text.length; } });
let b = box("12+3", 4); replyCalcEdit(b, "back"); check("end", b.value === "12+" && b.selectionStart === 3, b.value);
b = box("12+3", 2); replyCalcEdit(b, "back"); check("caret", b.value === "1+3" && b.selectionStart === 1, b.value);
b = box("12+3", 0); replyCalcEdit(b, "back"); check("start", b.value === "12+3", b.value);
b = box("12+3", 1, 3); replyCalcEdit(b, "back"); check("selection", b.value === "13", b.value);
b = box("12", 2); replyCalcEdit(b, "+"); check("types", b.value === "12+", b.value);
b = box("12", 2); replyCalcEdit(b, "clear"); check("clear", b.value === "", b.value);
b = box("2*", 2); replyCalcEdit(b, "paren"); check("opens", b.value === "2*(", b.value);
b = box("2*(3+4", 6); replyCalcEdit(b, "paren"); check("closes", b.value === "2*(3+4)", b.value);
b = box("2*(3+", 5); replyCalcEdit(b, "paren"); check("opens after a sign", b.value === "2*(3+(", b.value);
b = box("12", 2); replyCalcEdit(b, "paren"); check("none open", b.value === "12(", b.value);
"""
    assert not _failed(_node(source, driver, tmp_path)), _failed(_node(source, driver, tmp_path))


def test_the_keypad_hands_every_key_but_equals_to_the_one_editor() -> None:
    pad = _function(PANES, "replyCalcKeypad")
    assert "replyCalcEdit(box, text)" in pad
    assert "setRangeText" not in pad, "one place edits the box"


# --- (2) = shows that it worked -------------------------------------------------------------------------------


def test_equals_puts_the_figure_in_the_box() -> None:
    """Before: = after "2+3" left the box as it was and only dropped the preview's tint, so nothing moved."""
    work = _function(PANES, "replyCalcWorkPane")
    assert "run(true, true)" in work, "the = key runs a final sum that fills the box"
    assert re.search(r"if \(fill && last\)[^\n]*box\.value = ", work)
    # Enter and a sum opened from a note keep what was typed.
    assert "if (input) run(true);" in work and 'event.key !== "Enter"' in work


# --- (3) the widget is as tall as what is on it ---------------------------------------------------------------


def test_the_calculator_widgets_are_not_capped_at_320() -> None:
    # In the lazy sheet both widgets' module (replyKit) loads, which comes after boot CSS's 320px caps.
    css = (CSS / "reply-kit-lazy.css").read_text(encoding="utf-8")
    rule = re.search(r'\.dash-widget:is\(\[data-widget="calculator"\], \[data-widget="convert"\]\) \.dash-body \{([^}]*)\}', css)
    assert rule and "max-height: none" in rule.group(1) and "overflow: visible" in rule.group(1)
    dash = (ROOT / "frontend" / "js" / "dashboard.js").read_text(encoding="utf-8")
    for name in ("calculator", "convert"):
        assert re.search(rf'\b{name}: \{{[^\n]*module: "replyKit"', dash), name
    assert '"/css/reply-kit-lazy.css"' in re.search(r"replyKit: \[[^\]]*\]", app_js_text()).group(0)


def test_an_inline_calculator_does_not_scroll_inside_itself() -> None:
    css = (CSS / "reply-kit-lazy.css").read_text(encoding="utf-8")
    rule = re.search(r"\.calc-inline \.calc-panes \{([^}]*)\}", css)
    assert rule and "overflow: visible" in rule.group(1) and "flex: none" in rule.group(1)


# --- (4) no Units tab in the Calculator widget ----------------------------------------------------------------


def test_the_calculator_widget_is_the_sum_alone() -> None:
    line = next(row for row in DASH.splitlines() if "calculator: {" in row)
    assert 'openCalculator.inline(body, "work", { only: true })' in line
    assert "conversions" not in line.split("mount:")[0], "its description no longer offers Units"
    convert = next(row for row in DASH.splitlines() if "convert: {" in row)
    assert 'openCalculator.inline(body, "convert", { only: true })' in convert, "the Convert widget stays"


def test_help_says_the_widget_is_the_sum_alone() -> None:
    assert "Calculator widget draws Sum and Units" not in HELP
    assert "Calculator widget draws Sum alone" in HELP


# --- (5) a negative length is said, not refused ---------------------------------------------------------------


def test_a_negative_length_gets_a_one_line_note(ai_client) -> None:
    got = ai_client.get("/utilities/work", params={"q": "-15 km to miles"}).json()
    assert "error" not in got
    assert got["answer"].startswith("-15 kilometres is -9.32"), got
    assert got["note"] == "A length is never below zero, so this converts the number as typed.", got
    assert "Note" not in got["read_as"] and "Note" not in got["answer"]


def test_mass_area_and_volume_get_it_too(ai_client) -> None:
    for asked, word in (("-2 kg to pounds", "mass"), ("-3 square metres to square feet", "area"), ("-1 litres to US gallons", "volume")):
        got = ai_client.get("/utilities/work", params={"q": asked}).json()
        assert got.get("note", "").startswith(f"A {word} is never below zero"), (asked, got)


def test_a_negative_temperature_and_a_positive_length_get_no_note(ai_client) -> None:
    for asked in ("-15 °C to °F", "15 km to miles", "-40 °F to °C"):
        got = ai_client.get("/utilities/work", params={"q": asked}).json()
        assert "error" not in got and "note" not in got, (asked, got)


def test_the_panel_shows_the_note_on_the_read_line() -> None:
    show = _function(KIT, "replyCalcShow")
    assert "got.note" in show
