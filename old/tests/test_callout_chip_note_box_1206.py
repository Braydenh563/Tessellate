"""The callout chip acts in the editor it was clicked in (the owner, 2026-12-06: "that
dropdown doesnt work or open anything", a callout in a note box).

The Live decorations mount in note boxes as well as the document, but the kind menu, the
rewrite and the fold reached for the document's editor, so in a note box they found no
callout and did nothing. Measured on :8792 (scratchpad calloutnote.js): before, no menu;
after, the menu opens and Tip rewrites the head to `[!tip]`.
"""

import re

from tests._app_js import frontend_text


def test_the_mousedown_hands_the_clicked_view_on():
    cm = frontend_text("documents-cm.js")
    assert re.search(r"docCalloutKindMenu\(lineOf\(kindButton, [^)]*\), box\.left, box\.bottom \+ 4, view\)", cm)
    assert re.search(r"docToggleCalloutFold\(lineOf\(fold, [^)]*\), view \|\| docCmView\)", cm)


def test_the_menu_and_the_rewrite_use_that_views_surface():
    src = frontend_text("documents-callouts.js")
    assert "function docCalloutKindMenu(at, x, y, view = null)" in src
    assert "function docSetCalloutHead(at, kind, fold, view = null)" in src
    assert "docSetCalloutHead(at, kind, fold, view)" in src
    assert "function docToggleCalloutFold(at, view = docCmView)" in src
    picker = re.search(r"function docCalloutSurface\(view\) \{(.*?)\n\s*\}", src, re.S).group(1)
    assert "noteSurfaceFor(view.dom)" in picker and "docSurface()" in picker
