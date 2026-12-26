"""INBOX 1447: "If i delete a colour swatch in the quick sketch, it is hard to
resave it as a colour swatch, also make sure th delete button isnt so big the
user can fumble delete it".

What was asked still holds; how it is drawn moved with the redesign of
2026-12-22 ("can new custom colours be better shown in the quick sketck??").
The x had a cell of its own beside the swatch, so every colour of the
person's own stood 20px further apart than the palette's and the hover showed
a button in the gap. It is now a 16px mark on the corner of a 32px place. The
fumble it guards against is measured instead of assumed: the swatch's centre
and three quarters of its disc are the swatch's own, a removal leaves the
place empty and moves nothing, and it says so with an Undo that puts the
colour back where it was. Adding a colour again is the one button, "Add to
yours", in the one picker.
"""

import re
from pathlib import Path

from tests._guide import guide

ROOT = Path(__file__).resolve().parents[1]
PAD = (ROOT / "frontend" / "js" / "sketch-pad.js").read_text(encoding="utf-8")
COLOUR = (ROOT / "frontend" / "js" / "sketch-colour.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend" / "css" / "sketch-pad.css").read_text(encoding="utf-8")
HOST = (ROOT / "frontend" / "js" / "sketch-host.js").read_text(encoding="utf-8")


def _fn(name: str) -> str:
    start = COLOUR.index(f"function {name}(")
    return COLOUR[start : COLOUR.index("\n  }\n", start)]


def _rule(selector: str) -> str:
    start = CSS.index(f"\n{selector} {{") + 1
    return CSS[start : CSS.index("}", start)]


def test_removing_a_colour_offers_undo_that_puts_it_back_in_place() -> None:
    body = _fn("forget")
    assert "S.host.toastAction(" in body and '"Undo"' in body
    assert "c === colour ? null : c" in body, "its place stays, empty"
    assert "i === at ? colour : c" in body, "Undo restores the colour where it was"
    assert "toastAction: (message, label, run) => toastAction(message, label, run)" in HOST


def test_there_is_one_way_to_add_a_colour_and_it_says_so() -> None:
    """The dropper in a dashed box and a bare plus stood side by side, and
    nothing said which of them added a colour."""
    build = COLOUR[COLOUR.index("function buildPalette()") : COLOUR.index("function paintYours()")]
    assert build.count('icon("plus")') == 1 and '"data-sp": "add"' in build and '"aria-label": "Add a colour of your own"' in build and 'title: "Add a colour of your own"' in build
    assert "eyedropper" not in build, "the dropper is inside the picker"
    #: The + opens the app's one picker, with the dropper and "Add to yours" as its extras.
    picker = _fn("openPicker")
    assert 'icon("eyedropper")' in picker and "Pick from the page" in picker and "ColourPicker.open(" in picker
    paint = _fn("paintAdd")
    assert '"Add to yours"' in paint and "aria-disabled" in paint and "is in the palette" in paint


def test_the_remove_mark_is_small_and_leaves_the_colour_its_centre() -> None:
    rule = _rule(".sp-root .sp-unpick")
    assert "position: absolute" in rule and "top: -1px" in rule and "right: -1px" in rule
    assert "width: var(--space-6)" in rule, "16px on the corner of a 32px place: it ends short of the centre"
    assert "visibility: hidden" in rule


def test_the_pad_help_names_the_way_to_add_and_remove() -> None:
    #: The pad's own card says the first four things; this is on the Guide's page for it (standing order 13).
    colours = guide("quick-sketch").split("## Colours", 1)[1].split("## ", 1)[0]
    assert "Add makes a colour" in colours and "takes it off" in colours


def test_the_remove_mark_is_a_quiet_glyph_not_a_badge() -> None:
    """INBOX 1450, the owner: "that x delete button is off in design". A 12.9px
    glyph filled its 16px disc, and a tap on a touch screen left the hover fill
    on. The glyph is the smallest text step, muted, and inks only under the pointer."""
    assert re.search(r"\.sp-unpick > :is\(i, svg\) \{\s*font-size: var\(--text-sm\);", CSS)
    assert "color: var(--muted)" in _rule(".sp-root .sp-unpick")
    assert re.search(r"\.sp-root \.sp-unpick:is\(:hover, :focus-visible\) \{\s*color: var\(--ink\);", CSS)
