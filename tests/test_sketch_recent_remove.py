"""A colour of your own can be taken off the quick sketch again (the owner,
2026-10-29: "if the user adds custom colours to the colours at the top of the
quick sketch, that they can easily remove them if they wish").

Each has its own remove button beside it in the markup (a sibling, never
nested in the swatch), shown on hover and focus; Delete or Backspace on the
colour removes it too, and so does its context menu. The list in prefs
follows. Since 2026-12-22 the row is "Yours" and lives in sketch-colour.js.
"""

import re
from pathlib import Path

from tests._guide import guide

ROOT = Path(__file__).resolve().parents[1]
PAD = (ROOT / "frontend" / "js" / "sketch-pad.js").read_text(encoding="utf-8")
COLOUR = (ROOT / "frontend" / "js" / "sketch-colour.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend" / "css" / "sketch-pad.css").read_text(encoding="utf-8")


def _fn(name: str, text: str = COLOUR, indent: str = "  ") -> str:
    start = text.index(f"function {name}(")
    return text[start : text.index(f"\n{indent}}}\n", start)]


def test_forgetting_a_colour_updates_the_list_and_prefs():
    assert "keep(S.yours.map(" in _fn("forget")
    body = _fn("keep")
    assert 'S.host.prefs.set("recent", places.filter(Boolean))' in body
    assert "paintYours()" in body


def test_each_colour_of_yours_has_a_sibling_remove_button():
    body = _fn("paintYours")
    assert 'class: "sp-place" }, swatch(' in body
    assert 'class: "sp-unpick"' in body
    assert re.search(r'"aria-label": `Remove \$\{colour\}', body)
    assert "forget(colour)" in body


def test_delete_key_and_the_context_menu_remove_a_focused_colour():
    places = COLOUR[COLOUR.index('"data-sp": "places"') :][:200]
    assert "onkeydown: placeKey" in places and "oncontextmenu: placeMenu" in places
    body = _fn("placeKey")
    assert '"Delete"' in body and '"Backspace"' in body and "forget(colour)" in body
    assert "Remove from yours" in _fn("placeMenu")


def test_remove_buttons_stay_out_of_the_arrow_rove():
    assert "button:not(.sp-unpick)" in _fn("roveItems", PAD)


def test_remove_button_shows_on_hover_and_focus_and_a_finger_has_the_picker():
    """A finger had the 16px mark always on, which is no target for one (the
    floor is 44): there the picker's own button removes the colour."""
    assert ".sp-place:is(:hover, :focus-within) .sp-unpick" in CSS
    coarse = CSS[CSS.index("@media (pointer: coarse) {\n  .sp-root .sp-place") :][:160]
    assert "visibility: hidden" in coarse
    assert '"Remove from yours"' in _fn("paintAdd")


def test_the_pad_help_says_how():
    #: The pad's own card says the first four things; this is on the Guide's page for it (standing order 13).
    colours = guide("quick-sketch").split("## Colours", 1)[1].split("## ", 1)[0]
    assert "Delete" in colours and "Yours" in colours
