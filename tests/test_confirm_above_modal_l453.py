"""L453: confirmDialog and promptDialog mount inside the open modal `<dialog>`.

A `showModal()` dialog sits in the top layer above the whole document and makes
everything outside it inert, so a confirm appended to `<body>` opened beneath
the dialog that asked it (and could not be pressed). The help popovers mount
inside the open dialog for the same reason (menus.js `wireHelpPopover`).
"""

from tests._app_js import frontend_text

APP = frontend_text("app.js")
ASKERS = {"dialogs.js": 2, "settings-appearance.js": 1, "chat-copy.js": 1}


def test_both_dialogs_mount_in_the_open_modal():
    host = APP[APP.index("confirmDialog.host = ") :][:200]
    assert "dialog:modal" in host
    #: By file, so a dialog that stops mounting there is named: the yes/no and the typed one, which sections
    #: Reset keeps (2026-12-24), and what a copied chat includes (L-chat-3658).
    mounts = {name: frontend_text(name).count("open(confirmDialog.host())") for name in ASKERS}
    assert mounts == ASKERS
    assert APP.count("open(confirmDialog.host())") == sum(ASKERS.values()), "a dialog in a file not listed here"
    assert " open();" not in APP[APP.index("function confirmDialog(") : APP.index("function dialogLife(")]
