"""Source text: one row is a browser measure; these pin the rules that give it.

A phone bar keeps one row (L-ui-modernisation-8253, 8254)."""

from pathlib import Path

from tests._app_js import frontend_text, index_html_text

CSS = (Path(__file__).resolve().parents[1] / "frontend/css/07-whiteboard-misc.css").read_text(encoding="utf-8")


def test_a_resize_dropped_during_the_settle_is_looked_at_after_it():
    js = frontend_text("phone-dock-folding.js")
    assert "missed.set(owner, missed.get(owner) ?? from);" in js
    assert "if (!missed.has(owner)) return;" in js


def test_an_empty_actions_zone_takes_the_more_menu():
    assert "actions.insertBefore(more, actions.lastElementChild)" in frontend_text("phone-dock-folding.js")
    promises = index_html_text().split('data-dock-name="promises"', 1)[1].split('id="promises-help-body"', 1)[0]
    assert 'class="dock-actions"' in promises


def test_the_filled_action_says_new_on_a_narrow_phone():
    html = index_html_text()
    assert 'aria-label="New goal"' in html and '<span class="dock-noun"> goal</span>' in html
    assert ".dock .dock-actions .dock-noun {\n    display: none;" in CSS
    assert 'id="draft-undo" class="ghost small" type="button" disabled data-fold-narrow' in html


def test_asks_history_search_keeps_its_width():
    css = (Path(__file__).resolve().parents[1] / "frontend/css/01-forms-settings.css").read_text(encoding="utf-8")
    assert "flex: 1 1 12rem;" in css.split(".ask-history-toolbar > .ask-history-search {", 1)[1].split("}", 1)[0]
