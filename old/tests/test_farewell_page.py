"""Source text: the page is built after a body swap that only a browser run sees whole.

The Quit farewell page (`showFarewell`, app-reset.js): a landmark with a focused heading, the app's mark,
the title set, no wash behind it, and nothing left parked on <html>."""
import re

from tests._app_js import app_js_text


def _fn():
    text = app_js_text()
    start = text.index("function showFarewell()")
    return text[start : text.index("\n}\n", start)]


def test_quit_hands_the_page_to_showfarewell_not_innerhtml():
    text = app_js_text()
    assert "showFarewell();" in text
    assert "document.body.innerHTML" not in text[text.index("async function quitApp()") : text.index("function showFarewell()")]


def test_farewell_is_a_landmark_with_a_focused_heading_and_a_title():
    body = _fn()
    assert 'createElement("main")' in body
    assert 'setAttribute("aria-labelledby", "farewell-title")' in body
    assert "heading.focus(" in body
    assert 'document.title = "Tessellate stopped"' in body
    assert "renderEmblem(mark" in body


def test_farewell_removes_layers_parked_on_html():
    assert "root.children" in _fn() and "node.remove()" in _fn()


def test_farewell_copy_follows_the_rules():
    body = _fn()
    for line in re.findall(r'textContent = "([^"]+)"', body):
        assert chr(8212) not in line and "!" not in line


def test_farewell_surface_is_the_page_token_without_blobs():
    css = (__import__("pathlib").Path(__file__).parent.parent / "frontend/css/07-whiteboard-misc.css").read_text(encoding="utf-8")
    rule = css[css.index("html.is-farewell {") :].split("}", 1)[0]
    assert "background: var(--page);" in rule
    assert "radial-gradient" not in rule and "!important" not in rule


def test_farewell_mark_is_centred():
    #: The owner, 2026-12-07: "can the tessellate logo be centred". The mark's art is a block, so the card's
    #: text-align never reached it and it sat at the card's left edge.
    css = (__import__("pathlib").Path(__file__).parent.parent / "frontend/css/07-whiteboard-misc.css").read_text(encoding="utf-8")
    rule = css[css.index(".farewell-emblem {") :].split("}", 1)[0]
    assert "display: flex;" in rule and "justify-content: center;" in rule
