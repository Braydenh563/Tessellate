"""Source text: the sidebar is drawn only in a browser.

A tester looking for a binned note found no Bin in the Notes sidebar: it was four presses
away, through the Library. Its row closes the list and opens the Library's bin.
"""

from tests._app_js import app_js_text


def test_the_notes_sidebar_ends_with_a_way_into_the_bin():
    js = app_js_text()
    draw = js[js.index("function drawSidebar() {") :]
    draw = draw[: draw.index("sidebarRovingRows(ul);")]
    row = draw.index('sheetRow("ph:trash Bin"')
    assert row > draw.index("addRow(category, count, category)")
    assert 'revealFeature("library-bin")' in draw[row : row + 200]


def test_the_bin_stays_last_after_the_folds_add_rows():
    """"Show N empty" and nested categories are appended after the drawing, so the folding puts the bin back at the end."""
    js = app_js_text()
    fold = js[js.index("function foldSide(pressed) {") :]
    fold = fold[: fold.index("\n  }\n")]
    assert fold.index('querySelector(".category-bin-row")') > fold.index("sidebarEmptyRows();")
