"""Pin and Delete in Ask history work from the keyboard (chat hunt, 2026-12-22).

Enter on either was taken by the row they sit in, which opened the question and stopped the button's own press.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_enter_on_a_button_in_the_row_is_the_buttons():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    js = (JS_DIR / "ask-history.js").read_text(encoding="utf-8")
    row = re.search(r"^  function askHistoryRow\(.*?^  \}", js, re.S | re.M).group(0)
    script = f"""const log = [], node = () => ({{ dataset: {{}}, on: {{}}, setAttribute() {{}}, appendChild() {{}}, append() {{}}, addEventListener(type, run) {{ this.on[type] = run; }} }});
const document = {{ createElement: node }}, setLabel = () => {{}}, relativeTime = () => "", nounCount = relativeTime, plainText = relativeTime, viewAskHistoryTurn = (id) => log.push(id);
{row}
const li = askHistoryRow({{ id: 5 }}), press = (target) => li.on.keydown({{ key: "Enter", target, preventDefault: () => log.push("taken") }});
press(node()); log.push("then"); press(li); console.log(JSON.stringify(log));"""
    assert json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout) == ["then", "taken", 5]
