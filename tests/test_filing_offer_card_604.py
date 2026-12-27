"""Source text: the card's fold and its chip overlay are layout, which the suite cannot run (no browser in pytest);
they were measured in the app (scratchpad sweep s604.js at 1440 wide: the line 54 to 24px with "+1", a real click on
the take half taking the title), and these tests pin the two lines that made it so (L-general-604).
"""

from __future__ import annotations

from pathlib import Path

from tests._app_js import app_js_text


def test_a_wrapped_gallery_line_is_refolded_and_the_chip_overlay_spares_its_halves():
    """Measured in the app at 1440 wide: the first card's line, fitted before the icon font landed, wrapped to 54px
    with the offer's chips on two rows and "+3" hidden, because a gallery line may wrap and so its scrollWidth never
    exceeded its width. And a real click at the centre of a take half hit the chip's own `::after` overlay (desktop
    only; the rule sat in the touch media query), so nothing was taken."""
    js = app_js_text()
    #: `cut(meta)` (note-cards.js) is where a wrapped line counts as over: scrollWidth alone never says so.
    assert "t.scrollWidth > t.clientWidth) || wrapped(meta)" in js
    assert "chips[chips.length - 1].offsetTop > chips[0].offsetTop" in js
    css = Path("frontend/css/01-forms-settings.css").read_text(encoding="utf-8")
    at = css.index("\n.entry-meta > .chip.suggested-tag::after {\n  content: none;")
    assert css[:at].count("{") == css[:at].count("}"), "the overlay rule is at the top level, not in a media query"


def test_a_long_category_is_cut_short_and_never_wraps_inside_its_chip():
    """Measured at 390 wide: "New: Reminders & Follow-Ups & Travel" stood on two lines, 47px in a 24px chip; 44 now."""
    css = Path("frontend/css/01-forms-settings.css").read_text(encoding="utf-8")
    rule = css.split(".entry-meta > .chip.suggested-tag > .suggested-tag-take > .ph-text {")[1].split("}")[0]
    for line in ("min-width: 0;", "overflow: hidden;", "text-overflow: ellipsis;", "white-space: nowrap;"):
        assert line in rule
