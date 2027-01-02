"""Source text: layout is measured in a browser; these pin the rules that give it.

The Notes pages' small faults (L-ui-modernisation-6958, 6959, 6960, 6961, 6962)."""

from pathlib import Path

from tests._app_js import app_js_text, index_html_text

ROOT = Path(__file__).resolve().parents[1]
ROOT_CSS = (ROOT / "frontend/css/07-whiteboard-misc.css").read_text(encoding="utf-8")


def test_a_sidebar_row_with_nothing_in_it_says_no_zero():
    assert 'count || ""' in app_js_text().split("drawSidebar.counted = ", 1)[1].split(";\n", 1)[0]


def test_capture_title_is_under_the_page_title():
    # One rule for the field since the landing (a second one lower down hid its padding from the next reader).
    rules = ROOT_CSS.split("\n.note-composer > #entry-title {")[1:]
    assert len(rules) == 1 and "font-size: var(--text-body);" in rules[0].split("}")[0]


def test_capture_tools_share_one_row_while_formatting_is_closed():
    assert ".note-composer:has(> .note-toolbar.is-collapsed) > #note-toolbar {" in ROOT_CSS


def test_the_writing_room_save_is_quiet_until_there_is_a_draft():
    assert "#writing-room #draft-save:disabled," in (Path(__file__).resolve().parents[1] / "frontend/css/writing-desk-lazy.css").read_text(encoding="utf-8")


def test_the_questions_dock_holds_the_way_to_what_was_learned():
    assert 'id="questions-learned"' in index_html_text()
    assert "questions-learned" in app_js_text()


def test_a_phone_card_offer_shares_the_category_line():
    assert "#entry-list .note-meta > .chip.filing-offer {" in ROOT_CSS


def test_the_suggested_questions_are_the_empty_page():
    #: One block with what was asked before since 2026-12-27 (L-general-12852, test_ask_starters_1227.py).
    assert ".ask-starters {\n  display: grid;" in (ROOT / "frontend/css/ask-starters-lazy.css").read_text(encoding="utf-8")
    assert "body:not(.scroll-top-visible) #ask > .ask-query-row,\n  body:not(.scroll-top-visible) #ask > .notice {" in ROOT_CSS
