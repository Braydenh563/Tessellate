"""L453: confirmDialog and promptDialog mount inside an open native <dialog>.

A native modal sits in the browser's top layer, above any z-index, so a confirm
appended to body opened beneath it (measured: recovery-key-dialog open, the
confirm button was not the element at its own centre). Inside the dialog it
shares the top layer and the 2100 z-index puts it on top.

Reads source text because the top-layer stacking happens only in a browser with a native dialog open.
"""

from __future__ import annotations

from tests._app_js import app_js_text

JS = app_js_text()
MOUNT = '(document.querySelector("dialog[open]") || document.body).appendChild(overlay)'


def test_confirm_and_prompt_mount_in_the_open_dialog():
    assert JS.count(MOUNT) >= 2
    for name in ("function confirmDialog(", "function promptDialog("):
        at = JS.index(name)
        assert MOUNT in JS[at : at + 9000]
