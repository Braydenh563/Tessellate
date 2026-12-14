"""Source text: a card's buttons never push its title or first lines aside (CSS geometry, measured in the sweep below).

The owner, 2026-12-13: "the titles and text at the top of notes get pushed to
the side to make room for th ebuttons in the corner of each note". The strip
sat in the card's top-right corner and a float on `.entry-content::before`
reserved it about 144px, so in a 240px Gallery card the first line was 80px
wide. In both card views the strip now takes the time's place at the end of
the details line (the card's last line), so the text uses the full width; the
float is kept for Rows only, where the strip lives on the row's one line.
Measured with scratchpad sweep.js: first line equal to the content width and
0 px² of button-on-text overlap at 360 to 2560, both themes, hover, focus and
touch.
"""

import re

from tests._css_paths import css_text


def _rules(selector_part: str) -> list[str]:
    css = re.sub(r"/\*.*?\*/", "", css_text(), flags=re.S)
    return [m.group(0) for m in re.finditer(r"(?:(?<=[{}])|\A)[^{}]*\{[^{}]*\}", css) if selector_part in m.group(0).split("{")[0]]


def test_the_first_line_float_is_rows_only():
    for rule in _rules(".entry-content::before"):
        head = rule.split("{")[0]
        if "#entry-list" in head and "width" in rule and "float" in rule:
            for sel in head.split(","):
                assert ".is-rows" in sel and ":not(.is-rows)" not in sel, sel.strip()


def test_card_views_put_the_strip_on_the_details_line():
    css = css_text()
    block = css[css.index("Card actions take the time's place") :]
    assert "#entry-list:not(.is-rows) > li .entry-meta-end" in block
    assert "bottom:" in block.split("#entry-list:not(.is-rows) > li .entry-meta-end", 1)[1].split("}", 1)[0]
    #: The line keeps the strip's room at rest as well as on hover (the owner,
    #: 2026-12-14: a hover-only margin refitted and reflowed the line), and the
    #: time sits in that room, so a hover changes nothing but what shows there.
    assert re.search(r"#entry-list:not\(\.is-rows\) > li > \.entry-meta \{\s*margin-inline-end:", block)
    date = block.split("#entry-list:not(.is-rows) > li > .entry-meta > .entry-date {", 1)[1].split("}", 1)[0]
    assert "position: absolute" in date
    hover = re.search(r":has\(\.entry-actions\.menu-open\)\) > \.entry-meta > \.entry-date \{([^}]*)\}", block).group(1)
    assert "visibility: hidden" in hover and "display: none" not in hover


def test_touch_lane_reaches_the_card_views():
    css = re.sub(r"/\*.*?\*/", "", css_text(), flags=re.S)
    m = re.search(r"@media \(hover: none\) and \(min-width: 600px\) \{([^@]*?)\}\s*\}", css)
    # (1,1,1) after the card views' `#entry-list:not(.is-rows) li` padding, so it wins.
    assert m and "#entry-list > li:not(.list-window-sentinel, :has(textarea))" in m.group(1)


def test_the_more_chip_never_folds_to_a_blank_icon():
    """Source text: the fit's word-folding list excludes the "+N" chip.

    Its words are its only content, so `is-icon` hid them and left an empty
    24px square on a hovered Gallery card (the owner, 2026-12-14).
    """
    from tests._app_js import app_js_text

    js = app_js_text()
    sel = re.search(r'":scope > \.chip:not\(([^)]*)\) > \.ph-text"', js)
    assert sel and ".note-meta-more" in sel.group(1)
