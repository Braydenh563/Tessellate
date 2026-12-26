"""L453: confirmDialog and promptDialog mount inside the open modal `<dialog>`.

A `showModal()` dialog sits in the top layer above the whole document and makes
everything outside it inert, so a confirm appended to `<body>` opened beneath
the dialog that asked it (and could not be pressed). The help popovers mount
inside the open dialog for the same reason (menus.js `wireHelpPopover`).
"""

from tests._app_js import frontend_text
from tests._js_run import function, run

APP = frontend_text("app.js")
ASKERS = {"dialogs.js": 2, "settings-appearance.js": 1, "chat-copy.js": 1}


def test_both_dialogs_mount_in_the_open_modal():
    """The yes/no, the typed one and Reset's list hand the topmost open modal to `open`; with none, the page."""
    source = "\n".join(function("dialogs.js", name) for name in ("confirmDialog.host", "confirmDialog", "promptDialog"))
    #: Since 2026-12-24 which sections Reset keeps is asked in the same host.
    source += "\n" + function("settings-appearance.js", "askResetSections") + "\n" + function("settings-appearance.js", "make")
    stands = """
    const modals = [], hosts = [];
    const el = () => ({ dataset: {}, classList: { add() {} }, append() {}, appendChild() {}, insertBefore() {}, setAttribute() {},
      addEventListener() {}, focus() {}, select() {} });
    const document = { createElement: el, body: "the page", querySelectorAll: (selector) => (selector === "dialog:modal" ? modals : []) };
    const RESET_KEYS = {};
    const smallButton = el;
    const dialogLife = (overlay, done) => ({ close: done, open: (host) => (hosts.push(host), done(false)) });
    """
    body = """
    confirmDialog.verb = () => "Delete";
    for (const open of [[], ["under", "over"]]) {
      modals.splice(0, modals.length, ...open);
      await confirmDialog("Delete it?"); await promptDialog("Name it"); await askResetSections("Reset", [{ key: "colours", name: "Colours", count: 2 }]);
    }
    return hosts;
    """
    assert run(source, stands, body) == ["the page"] * 3 + ["over"] * 3


def test_every_dialog_mount_is_listed_by_file():
    """Source text: which files mount a dialog is a fact about the words; the run above proves what each does."""
    host = APP[APP.index("confirmDialog.host = ") :][:200]
    assert "dialog:modal" in host
    #: By file, so a dialog that stops mounting there is named: the yes/no and the typed one, which sections
    #: Reset keeps (2026-12-24), and what a copied chat includes (L-chat-3658).
    mounts = {name: frontend_text(name).count("open(confirmDialog.host())") for name in ASKERS}
    assert mounts == ASKERS
    assert APP.count("open(confirmDialog.host())") == sum(ASKERS.values()), "a dialog in a file not listed here"
    assert " open();" not in APP[APP.index("function confirmDialog(") : APP.index("function dialogLife(")]
