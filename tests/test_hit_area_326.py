"""Source text: CSS rules are read as text because a headless test cannot measure a touch overlay (L-ui-modernisation-326, 380): small chips, swatches and wiki links take presses out to `--target-min` (WCAG 2.5.8)."""

from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def test_the_overlay_covers_chips_swatches_and_wiki_links():
    text = (CSS / "01-forms-settings.css").read_text(encoding="utf-8")
    head = text.index("**Hit area**")
    block = text[head : head + 1400]
    for sel in (".chip-interactive", ".suggested-tag-take", ".wiki-link", ".swatch-option"):
        assert sel in block
    assert "calc((100% - max(var(--target-min), 1.5rem)) / 2)" in block


def _read(name):
    return (CSS / name).read_text(encoding="utf-8")


def test_the_take_half_is_a_touch_floor_and_the_chip_overlay_is_off():
    text = _read("01-forms-settings.css")
    head = text.index("The take half's box is the touch floor too")
    block = text[head : head + 900]
    assert "min-height: var(--target-min)" in block
    assert "margin-block: calc((1.5rem - var(--target-min)) / 2)" in block
    # L-general-604 moved the chip's overlay-off rule out of the phone block to a desktop rule of its own (same effect, every width).
    assert ".entry-meta > .chip.suggested-tag::after {\n  content: none;" in text


def test_the_capture_tags_field_and_link_pill_menu_reach_the_floor():
    assert "min-height: var(--target-min)" in _read("capture-card-lazy.css").split(".capture-card-tags {", 1)[1][:400]
    text = _read("07-whiteboard-misc.css")
    assert "#entry-list > li .link-connection > .menu-wrap > button::after" in text
    assert "inset: calc((var(--control-h-hit) - var(--target-min)) / 2) 0;" in text


def test_the_note_editor_keeps_the_cards_reading_measure():
    """L-ui-modernisation-380: the edit surface was 1,118px (about 140 characters) at 2560."""
    text = _read("01-forms-settings.css")
    for measure, sel in (
        ("84ch", ".entry-list .note-composer.note-edit-surface {"),
        ("71ch", ':root[data-read-measure="narrow"] .entry-list .note-composer.note-edit-surface {'),
        ("101ch", ':root[data-read-measure="wide"] .entry-list .note-composer.note-edit-surface {'),
    ):
        assert f"max-width: {measure}" in text.split(sel, 1)[1][:60]
