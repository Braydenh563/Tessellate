"""A plain toast given an action draws its button: Undo on a cleared Guide chat, "Where you left off" after an unlock
(the review of 2026-12-22: only an error toast drew it, so six callers' buttons were never on screen)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

_PAGE = """
class El {
  constructor() { this.kids = []; this.on = {}; this.className = ""; }
  setAttribute() {} appendChild(k) { this.kids.push(k); return k; } append(...k) { this.kids.push(...k); }
  addEventListener(name, fn) { this.on[name] = fn; }
}
const document = { createElement: () => new El() }, box = new El(), life = [], ran = [];
const setTimeout = (fn, ms) => life.push(ms), clearTimeout = () => {}, dismissToast = () => {};
const notificationsMuted = () => false, toastHost = () => box, toastMerge = () => false, infoOff = () => {};
const toastMark = () => {}, toastCloseButton = () => new El(), toastStack = (_, fn) => fn(), setLabel = () => {};
const TOAST_LIFE_MS = 6000, SUPPORT_EMAIL = "", toastActions = (...b) => { const e = new El(); e.append(...b); return e; };
let lastToastKey = "";
%s
%s
toast.refused = new Set();
toast.words = () => {};
toast.oneStop = (message) => message;
const labels = (el) => [el.textContent, ...el.kids.flatMap(labels)].filter(Boolean);
const out = [];
for (const kind of [false, "info", true]) {
  box.kids = []; life.length = 0;
  toast(`Started ${kind}.`, kind, { action: ["Undo", () => ran.push(kind)] });
  const find = (el) => (el.className === "small toast-action" ? el : el.kids.map(find).find(Boolean));
  const button = find(box);
  button?.on.click();
  out.push([labels(box), Math.max(...life)]);
}
box.kids = [];
toast("Saved.");
console.log(JSON.stringify([out, labels(box), ran]));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_every_kind_of_toast_draws_and_runs_its_action():
    status = frontend_text("status.js")
    parts = [re.search(rf"^function {name}\(.*?^}}$", status, re.S | re.M).group(0) for name in ("toast", "toastActionButton")]
    parts[0] += re.search(r"^toast\.life = .*$", status, re.M).group(0)
    run = subprocess.run(["node", "-e", _PAGE % tuple(parts)], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr
    (plain, info, error), saved, ran = json.loads(run.stdout)
    assert plain == [["Undo"], 8000] and info == [["Undo"], 8000]
    assert error == [["Undo", "Report this"], 9000]
    assert saved == [], "a toast with no action has no button but its close"
    assert ran == [False, "info", True]
