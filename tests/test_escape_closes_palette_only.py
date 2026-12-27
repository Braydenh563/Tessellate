"""Source text: which of two keydown listeners closes the palette, and in what order the layers are asked."""

from tests._app_js import app_js_text


def _between(text: str, start: str, end: str) -> str:
    at = text.index(start)
    return text[at : text.index(end, at)]


def test_the_palettes_box_leaves_escape_to_the_one_handler():
    #: Closing here let the same press reach the document handler with the
    #: palette already hidden, so it closed Settings or notifications as well.
    keys = _between(app_js_text(), 'input.addEventListener("keydown", (event) => {\n      if (event.key === "ArrowDown")', 'document.getElementById("finder-sort")')
    assert "closeFinder" not in keys and "Escape" not in keys


def test_the_palette_is_asked_before_anything_it_covers():
    text = app_js_text()
    palette = text.index("if (!e.helpPopoverSpent) closeFinder();")
    for under in ('closeNotifications();\n    $("notif-btn")', "closeSettingsModal();\n    return;"):
        assert palette < text.index(under), under
