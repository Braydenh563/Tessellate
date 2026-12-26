"""Settings that failed used to read as done: "Lock everywhere" and "Only this machine" each say so and stay as they were."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

HARNESS = """
const said = [];
const done = [];
const autoSessionOffered = false;
const confirmDialog = async () => true;
const voiceLine = (kind, what) => `${kind} ${what}`;
const toast = (text) => { said.push(text); };
const prefs = { remove: (key) => done.push("remove " + key) };
const location = { reload: () => done.push("reload") };
const refreshModelStatus = () => done.push("refresh");
const apiJson = async () => { if (FAILS) throw new Error("No answer"); return {}; };
const event = { target: { checked: true } };
(HANDLER)(event).then(() => console.log(JSON.stringify({ said, done, checked: event.target.checked })));
"""


def _press(control: str, kind: str, fails: bool) -> dict:
    text = frontend_text("settings-controls.js")
    found = re.search(rf'^wire\("{control}"\)\.addEventListener\("{kind}", (async \(e?\) => \{{.*?^\}})\);', text, re.S | re.M)
    assert found, control
    script = f"const FAILS = {json.dumps(fails)};" + HARNESS.replace("HANDLER", found.group(1))
    ran = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert ran.returncode == 0, ran.stderr
    return json.loads(ran.stdout)


def test_lock_everywhere_that_failed_says_so_and_keeps_the_page():
    assert _press("account-lock-all", "click", fails=True) == {"said": ["No answer"], "done": [], "checked": True}
    assert _press("account-lock-all", "click", fails=False)["done"] == ["remove token", "reload"]


def test_the_local_lock_that_failed_goes_back_and_claims_nothing():
    failed = _press("local-only-ai", "change", fails=True)
    assert failed["said"] == ["No answer"] and failed["checked"] is False
    saved = _press("local-only-ai", "change", fails=False)
    assert saved["checked"] is True and saved["said"] == ["Atlas is locked to this computer."]
