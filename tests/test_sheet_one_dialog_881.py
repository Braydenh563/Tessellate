"""L-chat-881: the phone's "How it answers" sheet was a dialog inside a dialog
of the same name, so a screen reader said it twice. A panel moved into a sheet
gives up its own dialog role while it is there.

Source text: openSheet needs a real DOM; the running app's tree is the measure."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_a_sheet_takes_the_dialog_role_off_what_it_holds():
    src = frontend_text("phone-shell.js")
    body = src[src.index("function openSheet(") :]
    built = body.index("build(card, close);")
    strip = body.index("""card.querySelectorAll('[role="dialog"]')""")
    assert built < strip
    give_back = body.index('e.setAttribute("role", "dialog")')
    assert give_back < body.index("onClose?.();"), "the role goes back before the panel goes home"
