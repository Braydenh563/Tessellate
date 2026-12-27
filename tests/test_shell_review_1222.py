"""Source text: these are layout contracts (measured in the running app; the numbers are in the CHANGELOG), and no browser runs in the unit suite.

The shell's independent review, 2026-12-22: a toast over the Guide's composer on
a phone, a menu cut with no sign of more rows, a Tray sheet titled twice, a lone
menu in an empty agent foot, a command palette '?' on a row of its own."""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import app_js_text
from tests._css_paths import css_text

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")


def _rule(selector: str) -> str:
    css = css_text()
    start = css.index(selector + " {")
    return css[start : css.index("}", start)]


def test_a_toast_measures_the_whole_dialog_and_stands_above_a_phone_sheet() -> None:
    js = app_js_text()
    assert '["[role=dialog]", "form, section"].map((s) => target.closest(s)).find(Boolean)' in js
    assert 'classList.toggle("is-above"' in js
    rule = _rule("#toast-box.is-above")
    assert "safe-area-inset-top" in rule and "bottom: auto;" in rule


def test_a_yielding_toast_is_gone_where_nothing_can_hover_it_back() -> None:
    css = css_text()
    band = css[css.index("@media (hover: none) {\n  #toast-box.is-yielding") :]
    assert "opacity: 0;" in band[:140]


def test_a_cut_menu_shades_its_foot_until_the_last_row() -> None:
    #: The document's ⋯ menu too (blind test 2026-12-23): it ended cleanly on "Page and toolbar" with five rows below.
    rule = _rule(":is(.action-menu, .help-body.help-popover, .dock-menu-list, .doc-dock-menu-list):not(.hidden)")
    assert "background-attachment: local, scroll;" in rule


def test_a_phone_menu_uses_the_more_sheets_row_and_more_of_the_window() -> None:
    row = _rule(".action-menu-card .action-menu .menu-item")
    more = _rule("\n.sheet-row")
    for line in ("gap: var(--space-4);", "font-size: var(--text-body);", "min-height: var(--target-min);"):
        assert line in row and line in more, line
    assert "max-height: 80dvh;" in _rule(".action-menu-card")


def test_the_tray_sheet_has_one_title() -> None:
    js = app_js_text()
    assert 'holder.id === "obj-tray" ? [popoverHead("Tray", clear, holder)] : clear' in js


def test_the_agents_foot_goes_when_it_has_nothing_to_say() -> None:
    assert "display: none;" in _rule(".command-palette-foot:not(:has(> :not(.hidden, :empty)))")


def test_the_palettes_help_sits_with_its_field() -> None:
    card = HTML[HTML.index('id="palette-card"') : HTML.index('id="palette-list"')]
    head = card[card.index('class="palette-head"') :]
    order = [head.index(key) for key in ('id="palette-input"', 'data-help-for="palette-help"', 'id="palette-close"')]
    assert order == sorted(order)
    assert "palette-foot" not in re.sub(r"command-palette-foot", "", HTML)


def test_back_to_top_waits_under_an_open_status_bar_panel() -> None:
    assert "visibility: hidden;" in _rule("#status-bar.has-panel ~ .scroll-home > .scroll-top")
    #: The class is the bar's own: on while any of its buttons is open.
    bar = (ROOT / "frontend/js/status-bar.js").read_text(encoding="utf-8")
    assert """classList.toggle("has-panel", Boolean(bar.querySelector('[aria-expanded="true"]')))""" in bar


def test_a_topics_chosen_shadow_can_be_seen():
    """A panel's 40px blur vanished round a 44px topic in light; the effect somebody picked has to show."""
    rule = re.search(r'\.wb-map-node\[data-effect="shadow"\][^{]*\{(.*?)\n\}', (ROOT / "frontend/css/library-lazy.css").read_text(), re.S)
    assert "box-shadow: var(--wb-sticky-shadow);" in rule.group(1)
