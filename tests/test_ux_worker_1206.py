"""Source text: UX audit rows 2026-12-06 (L-ui-modernisation-369 to 383), held in frontend text pytest cannot run."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
CSS = "".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "frontend" / "css").glob("*.css")))


def js(name):
    return (JS / name).read_text(encoding="utf-8")


def test_373_escape_before_the_palette_loads_closes_it():
    assert "window.closePalette ||=" in js("settings-wiring.js")
    assert "early?.cancelled" in js("app-palette.js")


def test_374_escape_dismisses_the_ai_status_popup_while_focused():
    assert 'classList.add("dismissed")' in js("wiring.js")
    assert ".ai-status-wrap.dismissed .ai-status-popup" in CSS


def test_371_dashboard_tab_name_contains_the_visible_word_home():
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    button = html[html.index('id="tab-btn-dashboard"') :].split("</button>", 1)[0]
    assert 'aria-label="Home dashboard"' in button and 'data-short="Home"' in button


def test_378_tour_card_has_a_name_before_its_title_is_filled():
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert 'data-panel-fixed aria-label="Guided tour"' in html


def test_379_show_more_is_outside_the_listbox():
    text = js("search.js")
    assert "results.after(more)" in text and "results.appendChild(more)" not in text


def test_377_wide_table_scroller_is_a_named_focusable_region():
    text = js("navigation.js")
    assert "box.tabIndex = 0;" in text and 'box.setAttribute("aria-label", "Table")' in text and "tableScroller()" in text


def test_383_boards_empty_state_offers_a_board_and_a_mind_map():
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    empty = html[html.index('<div id="library-boards-empty"') :].split("</div>", 1)[0]
    assert "library-boards-new-board" in empty and "library-boards-new-map" in empty
    assert 'wbNewUntitledBoard());' in js("whiteboard.js")


def test_382_copy_has_no_trailing_ellipsis_in_placeholders_and_no_entry_word():
    import re

    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert not re.search(r'placeholder="[^"]*…"', html)
    assert ">All Time<" not in html and "on any entry" not in html
    assert "Edit this entry" not in js("entry-card.js")


def test_370_composer_row_is_a_finger_tall_under_touch():
    assert "--control-h-body: var(--target-min);" in CSS


def test_369_help_popover_takes_focus_and_gives_it_back():
    text = js("menus-help.js")
    assert "panel.focus({ preventScroll: true })" in text and "trigger.focus({ preventScroll: true })" in text


def test_381_graph_dock_takes_the_shared_dock_padding():
    assert '''.graph-overlay .dock[data-dock-name="graph"] {
  /* The one dock inset''' in CSS and "padding: var(--space-3) var(--space-4);" in CSS


def test_375_keyboard_opened_popups_take_focus_in():
    assert "openNavHistoryMenu.focusFirst = function" in js("navigation.js")
    assert "openNavHistoryMenu.focusFirst(anchorEl, menu)" in js("navigation.js")
    assert "openNavHistoryMenu.focusFirst(button, menu)" in js("spaces-find.js")
    assert "openNavHistoryMenu.focusFirst(button, panel)" in js("chat-attach.js")


def test_376_timeline_day_heading_is_named_for_the_day():
    assert 'head.setAttribute("aria-label", label.textContent)' in js("timeline.js")


def test_372_settings_fills_a_phone_screen():
    assert "#settings-modal.modal-overlay > .modal-card {\n    width: 100%;" in CSS
