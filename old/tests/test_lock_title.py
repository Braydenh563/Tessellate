"""Source text: the lock screen kept "(2) Notes · Tessellate" in the window title (L-ui-modernisation-433).

Driven 2026-12-12: before the lock "(2) Notes · Tessellate", locked "Tessellate", unlocked "Notes · Tessellate".
"""

from tests._app_js import app_js_text


def test_the_title_is_bare_while_locked_and_repaints_on_each_lock_change():
    js = app_js_text()
    paint = js[js.index("function paintTitle() {"):]
    paint = paint[: paint.index("\n}\n")]
    assert 'classList.contains("notebook-locked")' in paint and "document.title = BASE_TITLE" in paint
    assert '"notebook-locked", !$("lock-overlay")' in js
    quiet = js[js.index("lockSeen.quiet = () => {"):]
    assert "  paintTitle();\n" in quiet[: quiet.index("};\n")]
