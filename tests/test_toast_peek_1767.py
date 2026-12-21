"""Source text: the reveal is pointer and key behaviour measured in the app. L-general-1767 (owner): a dimmed, yielding toast could not be read again."""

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
