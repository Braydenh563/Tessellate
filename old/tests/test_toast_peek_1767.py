"""Source text: the reveal is pointer and key behaviour measured in the app. L-general-1767 (owner): a dimmed, yielding toast could not be read again."""

from pathlib import Path

from tests._app_js import app_js_text
from tests._css_paths import css_text


def test_peek_on_hover_or_alt_and_still_click_through():
    js = app_js_text()
    assert "is-peek" in js
    assert 'e.key === "Alt"' in js and '"pointermove"' in js
    css = css_text()
    assert "#toast-box.is-yielding.is-peek > .toast.toast" in css
    i = css.index("#toast-box.is-yielding > .toast.toast")
    assert "pointer-events: none" in css[i : i + 200]


def test_a_button_drawn_whole_can_be_pressed():
    """The owner, 2026-12-26: "I cant click the x on that notification". Hovering drew it whole and it still took no press."""
    css = css_text()
    i = css.index("#toast-box.is-yielding.is-peek > .toast button")
    assert "pointer-events: auto" in css[i : i + 120]


def test_a_notice_stands_beside_the_guide_not_on_it():
    js = (Path(__file__).parents[1] / "frontend/js/toast-place.js").read_text(encoding="utf-8")
    assert ".sheet-modeless:not(.hidden, [data-panel-min]) > .sheet-card" in js
