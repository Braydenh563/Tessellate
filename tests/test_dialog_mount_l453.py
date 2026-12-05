"""Source text: the top-layer stacking happens only in a browser with a native dialog open.

L453: confirmDialog and promptDialog mount inside an open native <dialog>.

A native modal sits in the browser's top layer, above any z-index, so a confirm
appended to body opened beneath it (measured: recovery-key-dialog open, the
confirm button was not the element at its own centre). Inside the dialog it
shares the top layer and the 2100 z-index puts it on top.
"""

from __future__ import annotations

from tests._app_js import app_js_text

JS = app_js_text()
#: The other branch's host is the topmost open modal (`confirmDialog.host`), which a stacked pair of dialogs needs.
MOUNT = "confirmDialog.host().appendChild(overlay)"
HOST = 'confirmDialog.host = () => [...document.querySelectorAll("dialog:modal")].pop() || document.body;'


def test_confirm_and_prompt_mount_in_the_open_dialog():
    assert HOST in JS
    assert JS.count(MOUNT) >= 2
    for name in ("function confirmDialog(", "function promptDialog("):
        at = JS.index(name)
        assert MOUNT in JS[at : at + 9000]
