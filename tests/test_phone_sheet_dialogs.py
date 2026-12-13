"""UI_MODERNISATION 13.2 Dialogs row (L-ui-modernisation-301): the eight
dialogs that fit two thirds of a 390 window open as bottom sheets there. The
meeting dialog is built lazily (`surfaceBuild("meeting")`), after the boot pass
stamped the others, so its card stayed a centred card (sweep: no .modal-card
child at boot); a surface built later is stamped when it arrives."""
import re

from tests._app_js import frontend_text

EIGHT = {"extract-panel", "history-overlay", "connections-overlay", "binned-overlay",
         "skill-run-overlay", "wb-help-overlay", "meeting-overlay", "features-overlay"}


def test_the_eight_are_listed():
    js = frontend_text("phone-shell.js")
    block = js[js.index("const PHONE_SHEET_DIALOGS = ["):].split("];", 1)[0]
    assert set(re.findall(r'"([a-z-]+)"', block)) == EIGHT


def test_a_lazily_built_surface_is_stamped_when_it_arrives():
    js = frontend_text("phone-shell.js")
    assert "function phoneSheetDialogs(phone = window.matchMedia(PHONE_TABS).matches)" in js
    body = frontend_text("settings-body.js")
    build = body[body.index("function surfaceBuild("):][:2000]
    assert "window.phoneSheetDialogs?.()" in build
