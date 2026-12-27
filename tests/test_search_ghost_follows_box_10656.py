"""Source text: layout moves need a browser; measured there.

The inline completion stays after the typed word when a neighbour moves the box.
"""

from tests._app_js import app_js_text


def test_ghost_is_placed_again_when_a_neighbour_changes_size():
    js = app_js_text()
    assert "observeSize(el, searchSuggestMoved)" in js
