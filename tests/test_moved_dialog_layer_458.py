"""Source text: the reopen and close paths are run in node against a recording dialog,
sliced out of panel-movable.js; the geometry was measured in the running app.

L-ui-modernisation-458: a dragged native dialog drew under the page.

`panelModalSync` re-opens a moved dialog non-modal so the app beside it can be
used. `show()` leaves the top layer: measured at 1280 with the delete-space
dialog dragged 100px right and 60px down, it became `position: absolute`,
z-index auto, jumped from top 265 to top 60, and the hit test at its centre
returned `dash-find-text`. The non-modal dialog is now a manual popover, in the
top layer with no modal inertness; it leaves the top layer before it is made
modal again and when it closes.

The test runs `panelReopen` itself in node against a recording dialog."""
from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

FAKE_DIALOG = """
const calls = [];
const listeners = {};
const attrs = {};
const host = {
  open: true, modal: true, popOpen: false,
  close() { if (this.popOpen) throw new Error("close with the popover open"); calls.push("close"); this.open = false; },
  show() { if (this.popOpen) throw new Error("show with the popover open"); calls.push("show"); this.open = true; this.modal = false; },
  showModal() { if (this.popOpen || "popover" in attrs) throw new Error("showModal with a popover"); calls.push("showModal"); this.open = true; this.modal = true; },
  showPopover() { if (!("popover" in attrs)) throw new Error("no popover attribute"); calls.push("showPopover"); this.popOpen = true; },
  hidePopover() { calls.push("hidePopover"); this.popOpen = false; },
  set popover(v) { attrs.popover = v; }, get popover() { return attrs.popover ?? null; },
  hasAttribute(n) { return n in attrs; },
  removeAttribute(n) { if (n === "popover" && this.popOpen) { calls.push("hidePopover"); this.popOpen = false; } delete attrs[n]; },
  matches(s) { return s === ":popover-open" ? this.popOpen : s === ":modal" ? this.open && this.modal : false; },
  addEventListener(t, fn) { (listeners[t] ||= []).push(fn); },
};
global.HTMLDialogElement = function () {}; Object.setPrototypeOf(host, HTMLDialogElement.prototype);
global.window = { addEventListener() {}, removeEventListener() {} };
"""


def _run(script: str) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    js = frontend_text("panel-movable.js")
    body = js[js.index("function panelReopen(") : js.index("function panelModalSync(")]
    start = js.index('window.addEventListener("close", ({ target: d })')
    body += "const onClose = " + js[js.index("(", start + 30) : js.index(", true);", start)] + ";\n"
    out = subprocess.run([node, "-e", FAKE_DIALOG + body + script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_a_moved_dialog_stays_in_the_top_layer():
    r = _run('panelReopen(host, false); console.log(JSON.stringify({calls, pop: host.popOpen, attr: host.popover, modal: host.modal}));')
    assert r["calls"] == ["close", "show", "showPopover"]
    assert r["pop"] is True and r["attr"] == "manual" and r["modal"] is False


def test_put_back_in_the_middle_it_is_modal_again_without_the_popover():
    r = _run('panelReopen(host, false); panelReopen(host, true); console.log(JSON.stringify({calls, pop: host.popOpen, attr: host.hasAttribute("popover"), modal: host.modal}));')
    assert r["calls"][-3:] == ["hidePopover", "close", "showModal"]
    assert r["pop"] is False and r["attr"] is False and r["modal"] is True


def test_a_real_close_leaves_the_top_layer():
    r = _run('panelReopen(host, false); host.open = false; onClose({ target: host }); console.log(JSON.stringify({attr: host.hasAttribute("popover"), pop: host.popOpen}));')
    assert r["attr"] is False and r["pop"] is False


def test_the_reopens_own_close_event_keeps_the_new_popover():
    # The close event of the re-open fires after `show()`: the dialog is open again by then.
    r = _run('panelReopen(host, false); onClose({ target: host }); console.log(JSON.stringify({attr: host.popover, pop: host.popOpen}));')
    assert r["attr"] == "manual" and r["pop"] is True
