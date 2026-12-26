"""L453: confirmDialog and promptDialog mount inside the open modal `<dialog>`.

A `showModal()` dialog sits in the top layer above the whole document and makes
everything outside it inert, so a confirm appended to `<body>` opened beneath
the dialog that asked it (and could not be pressed). The help popovers mount
inside the open dialog for the same reason (menus.js `wireHelpPopover`).
"""

from tests._js_run import function, run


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
      await confirmDialog("Delete it?"); await promptDialog("Name it"); await askResetSections();
    }
    return hosts;
    """
    assert run(source, stands, body) == ["the page"] * 3 + ["over"] * 3
