"""L-ui-modernisation-3123: a newer Undo card takes the older one down, so it does not surface again."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

HARNESS = """
const card = () => ({ toastAct: null, matches: () => false, append() {} });
const box = { children: [], appendChild(n) { this.children.push(n); } };
const gone = [];
const document = { createElement: card };
const toastHost = () => box, toastMerge = () => false, keepToastAction = (m, l, run) => run;
const toast = { oneStop: (message) => message };
const toastActionButton = () => ({}), toastActions = () => ({}), toastCloseButton = () => ({});
const toastMark = (note, key) => { note.key = key; };
const toastStack = (b, change) => change();
const dismissToast = (t) => gone.push(t.key);
const setTimeout = () => 0;
FUNCTION
toastAction("Note moved to the bin", "Undo", () => {});
toastAction("Notebook file damaged", "Open", () => {});
toastAction("Tag renamed", "Undo", () => {});
console.log(JSON.stringify(gone));
"""


def test_only_the_older_undo_leaves() -> None:
    found = re.search(r"^function toastAction\(.*?^\}", frontend_text("status.js"), re.S | re.M)
    assert found
    ran = subprocess.run(["node", "-e", HARNESS.replace("FUNCTION", found.group(0))], capture_output=True, text=True, timeout=30, check=False)
    assert ran.returncode == 0, ran.stderr
    assert json.loads(ran.stdout) == ["a:Note moved to the bin:Undo"]
