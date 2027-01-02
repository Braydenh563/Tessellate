"""Source text: what these fix is layout and colour, and pytest has no layout engine; the words are the rules.

L-ui-modernisation-6972 and 8250: the Settings window's first setting stood 315px down a 900px window under a
heading that repeated the list beside it, a tab and a fold head with one name. L-ui-modernisation-6973: small
faults by pane. Measured in the running app at 1440 and 390, light and dark (numbers in CHANGELOG).
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "frontend"


def _js(name: str) -> str:
    return (ROOT / "js" / name).read_text(encoding="utf-8")


def _css(name: str) -> str:
    return re.sub(r"/\*.*?\*/", "", (ROOT / "css" / name).read_text(encoding="utf-8"), flags=re.S)


LAZY = _css("settings-controls-lazy.css")


def test_the_echoed_heading_is_marked_at_every_width():
    assert "function echoSettingsPaneTitle(name)" in _js("settings-sections.js")
    assert "window.echoSettingsPaneTitle?.(name)" in _js("settings.js")
    assert "function echoSettingsPaneTitle" not in _js("phone-settings-jump.js"), "one copy"


def test_from_820_the_head_stands_over_the_jump_row_and_the_row_keeps_clear():
    wide = LAZY[LAZY.index("@media (min-width: 820px) {") :]
    assert "height: 0;" in wide and "padding-inline-end: var(--pane-head-w)" in wide
    assert 'box.classList.toggle("pane-head-over", width > 0)' in _js("settings-sections.js")


def test_an_open_first_section_draws_no_head_and_a_keyboard_gets_it_back():
    panes = _js("settings-controls-panes.js")
    assert 'classList.toggle("fold-echo"' in panes
    assert "!rest.some((fold) => fold.open)" not in panes, "a second open section kept the first one's name twice"
    assert "details.fold-echo[open] > summary:not(:focus-visible)" in LAZY
    assert 'slot.closest("summary").offsetWidth <= 2' in _js("settings-sections.js"), "its '?' keeps the corner"


def test_an_intro_line_is_one_line_beside_the_head_and_privacy_has_one_height():
    assert "max-width: calc(68ch + var(--pane-head-w));" in LAZY
    seg = LAZY.split("#privacy-range {", 1)[1].split("}", 1)[0]
    assert "--settings-control-h: var(--target-min)" in seg and "var(--control-h-lg)" in seg


def test_peek_is_one_of_the_appearance_head_buttons():
    assert 'const peek = $("settings-peek")' in _js("settings-controls-panes.js")
    assert "#settings-peek" not in _css("03-dashboard-widgets.css"), "the title bar's rule went with it"


def test_on_a_phone_the_four_appearance_buttons_are_one_row():
    #: Glyphs for Peek, Pop out and Expand all at a phone too, so Reset stays on their row (390: 52px, was 107px).
    at = LAZY.index("#settings-appearance.pane-head-over > .dock #settings-peek,")
    assert LAZY[: at].rsplit("@media", 1)[1].startswith(" (min-width: 820px), (max-width: 599.98px) {")


def test_the_small_faults_by_pane():
    page = (ROOT / "surfaces" / "settings.html").read_text(encoding="utf-8")
    assert "From my language and region" not in page
    dropped = _css("06-timeline-dialogs.css").split("\n.log-dropped {", 1)[1].split("}", 1)[0]
    assert "background: var(--surface-2)" in dropped and "--warn" not in dropped
    assert 'extraNoticeMount($("xn-needle"), "needle").then(' in _js("status-settings.js"), "one notice at a time"
    active = _css("01-forms-settings.css").split(".modal-nav button.active {", 1)[1].split("}", 1)[0]
    assert "color: var(--accent-text)" in active
    assert ".modal-nav .search-field:is(:focus-within" in _css("07-whiteboard-misc.css")
