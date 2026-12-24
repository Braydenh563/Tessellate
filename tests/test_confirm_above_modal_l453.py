"""L453: confirmDialog and promptDialog mount inside the open modal `<dialog>`.

A `showModal()` dialog sits in the top layer above the whole document and makes
everything outside it inert, so a confirm appended to `<body>` opened beneath
the dialog that asked it (and could not be pressed). The help popovers mount
inside the open dialog for the same reason (menus.js `wireHelpPopover`).
"""

from tests._app_js import frontend_text

APP = frontend_text("app.js")


def test_both_dialogs_mount_in_the_open_modal():
    host = APP[APP.index("confirmDialog.host = ") :][:200]
    assert "dialog:modal" in host
    #: The yes/no, the typed one, and since 2026-12-24 which sections Reset keeps (settings-appearance.js).
    assert APP.count("open(confirmDialog.host())") == 3
    assert " open();" not in APP[APP.index("function confirmDialog(") : APP.index("function dialogLife(")]
