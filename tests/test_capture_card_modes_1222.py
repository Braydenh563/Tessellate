"""The capture card's Note and To-do switch carries each line over once (hunt 2026-12-22).

Measured: "milk" and "eggs", To-do, then Note again gave the body both the two
lines and "- [ ] milk", "- [ ] eggs" under them; To-do once more gave four
items. The body kept its words while the list held a copy of them.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR
from tests._js_scope import unwrapped

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

CARD = unwrapped((JS_DIR / "capture-card.js").read_text(encoding="utf-8"))


def _function(head: str) -> str:
    start = CARD.index(head)
    return CARD[start : CARD.index("\n}\n", start) + 3]


def _run(steps: str):
    script = """
const fields = { body: { value: "" }, items: {} };
const captureCard = { mode: "note", settle() {}, root: { querySelectorAll: () => [] } };
const captureCardField = (name) => fields[name];
let items = [""];
const captureCardItems = () => items, fillCaptureItems = (next) => { items = next.length ? next : [""]; };
const keepCaptureDraft = () => {}, focusCaptureCard = () => {};
const CAPTURE_TASK_LINE = /^\\s*(?:[-*+]\\s+(?:\\[[ xX]\\]\\s+)?)?/;
const say = (value) => console.log(JSON.stringify(value));
"""
    script += "".join(_function(f"function {name}(") for name in ("captureLinesToItems", "captureItemsToLines", "setCaptureMode"))
    done = subprocess.run(["node", "-e", script + steps], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_there_and_back_leaves_the_words_as_they_were():
    assert _run("""
fields.body.value = "milk\\neggs";
setCaptureMode("todo"); setCaptureMode("note"); const back = fields.body.value;
setCaptureMode("todo"); say([back, items]);
""") == ["milk\neggs", ["milk", "eggs"]]


def test_a_changed_list_comes_back_as_its_lines_and_nothing_twice():
    assert _run("""
fields.body.value = "milk\\neggs";
setCaptureMode("todo"); items = ["milk", "eggs", "bread"]; setCaptureMode("note"); say(fields.body.value);
""") == "- [ ] milk\n- [ ] eggs\n- [ ] bread"


def test_a_list_begun_as_one_still_becomes_lines():
    assert _run("""
captureCard.mode = "todo"; items = ["tea"]; setCaptureMode("note"); say(fields.body.value);
""") == "- [ ] tea"
