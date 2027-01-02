"""L-ui-modernisation-3249: a tap opens a bookmark's page, one filled button, labelled add form, no host banner."""

import re

from tests._app_js import frontend_text


def test_a_tap_on_a_title_opens_the_page_below_the_pane_width():
    page = frontend_text("library-bookmark-page.js")
    assert 'closest("a.bookmark-title")' in page
    assert "pane.isOpen()" in page.split('closest("a.bookmark-title")')[1][:300]


def test_the_pages_open_is_filled_only_in_the_sheet():
    assert 'if (!titled) open.classList.remove("ghost")' in frontend_text("library-bookmark-page.js")


def test_the_cover_is_the_pages_picture_only():
    assert "bookmark.picture ? [coverOf(bookmark)] : []" in frontend_text("library-bookmark-page.js")


def test_every_add_field_wears_its_label():
    html = frontend_text("surfaces/library.html")
    form = html.split('<form id="bookmark-form"')[1].split("</form>")[0]
    for name in ("url", "title", "group", "tags", "note"):
        assert re.search(rf'<label[^>]*>\s*<span[^>]*>[^<]+</span>\s*<(?:input|textarea)(?: [^>]*)? id="bookmark-{name}-input"', form), name
