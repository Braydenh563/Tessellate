"""Source text: the stacking order and the observer are only seen in a browser, which `scratchpad/ui-sweeps/totop1220.js` drives.

The back-to-top button sits under every open menu and follows its scroll area's own box (owner, 2026-12-20).

It drew over the document's ⋯ menu (a menu inside a card is held by the card's tier, `.dock-menu-open`, so a
button above that tier beat every menu however high the menu's own number was), and it stayed put when the
Suggestions panel opened under the editor, over the panel's header.
Browser proof: `scratchpad/ui-sweeps/totop1220.js` (elementFromPoint over the menu, rects against the panel).
"""
import re

from tests._app_js import app_js_text
from tests._css_paths import css_text
from tests._layers import resolve_z, z_in


def _rule(css: str, selector: str) -> str:
    start = css.index(f"\n{selector} {{")
    return css[start : css.index("}", start)]


def test_the_button_is_in_the_layer_below_an_open_menus_card():
    css = css_text()
    body = _rule(css, ".scroll-top")
    decl = re.search(r"z-index:\s*([^;]+);", body).group(1)
    assert "--layer-" in decl, "a layer token, never a number"
    button = z_in(body, css)
    opened = z_in(_rule(css, ".card:not(.doc-main).dock-menu-open,\n.card.doc-main.doc-view-menu-open"), css)
    assert button < opened, "an open menu's card must draw over the button"
    assert button > resolve_z(css, "calc(var(--layer-raised) + 2)"), "still over the page's own sticky and raised parts"


def test_the_button_stays_under_menus_popovers_and_dialogs():
    css = css_text()
    button = z_in(_rule(css, ".scroll-top"), css)
    for token in ("--layer-bar", "--layer-panel", "--layer-sheet", "--layer-over-modal", "--layer-menu"):
        assert button < resolve_z(css, f"var({token})")


def test_the_button_asks_again_when_its_scroll_area_changes_size():
    js = app_js_text()
    start = js.index('button.id = "scroll-top"')
    block = js[start : js.index("return scheduleUpdate;", start)]
    assert "observeSize((followed = target), sizeJob)" in block
    assert "observeSize.stop(followed, sizeJob)" in block


def test_a_phones_document_arrow_stands_in_the_foot_line():
    """L-documents-3288: over the page it hid the ends of the lines under it."""
    nav = app_js_text()
    assert 'const foot = tab === "documents" && innerWidth < 600 && $("doc-statusbar")' in nav
    css = css_text()
    assert "#tab-documents .doc-statusbar > .scroll-top {\n    position: static;" in css
