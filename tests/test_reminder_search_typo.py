"""Reminders search: "pasport" found nothing although "Renew passport" was open (Notes and Find anything both put a slip right)."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

SOURCE = frontend_text("shell-reminders.js")


def _spelled(typed: str) -> str:
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    start = SOURCE.index("loadReminders.words = ")
    body = SOURCE[start : SOURCE.index("\n};", SOURCE.index("loadReminders.spelled = ")) + 3]
    script = f"""
const loadReminders = {{}};
const lazyScript = async () => true;
const meaningWords = (t) => String(t).toLowerCase().match(/[a-z0-9]+/g) || [];
const meaningFold = (word) => ({{ pasport: "passport", zzzz: null }})[word] || null;
{body}
loadReminders.spelled({json.dumps(typed)}, [{{ text: "Renew passport" }}]).then((q) => console.log(JSON.stringify(q)));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_a_slip_is_put_right():
    assert _spelled("pasport") == "passport"


def test_words_that_find_something_or_nothing_stay_as_typed():
    assert _spelled("renew") == "renew"
    assert _spelled("zzzz") == "zzzz"
