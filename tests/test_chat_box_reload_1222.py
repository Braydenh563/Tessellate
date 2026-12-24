"""What is half written in the Chat box is there after a reload (chat hunt, 2026-12-22).

Capture and documents kept theirs; the Chat box came back empty. A private chat's words are never stored.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_words_come_back_once_and_a_private_chats_do_not():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    js = (JS_DIR / "chat-list.js").read_text(encoding="utf-8")
    piece = re.search(r"^//: \*\*The box after a reload\*\*.*?^\}\);", js, re.S | re.M)
    assert piece, "a reload empties the box"
    script = f"""const kept = {{}}, store = {{ getItem: (k) => kept[k] ?? null, setItem: (k, v) => {{ kept[k] = v; }}, removeItem: (k) => delete kept[k] }};
const load = (typed, isPrivate = false, waiting = []) => {{ let leave; const box = {{ value: "", addEventListener() {{}} }};
  new Function("sessionStorage", "onSurface", "$", "autoGrow", "chatConv", "addEventListener", "chatQueue", "document", String.raw`{piece.group(0).replace("`", "'")}`)(store, (name, run) => run(), () => box, () => {{}}, {{ private: isPrivate }}, (type, run) => {{ leave = run; }}, {{ items: waiting }}, {{ addEventListener() {{}} }});
  const found = box.value; box.value = typed; leave(); return found; }};
console.log(JSON.stringify([load("half a thought"), load(""), load("secret", true), load("half", false, ["first", "second"]), load("")]));"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr[-400:]
    assert json.loads(done.stdout) == ["", "half a thought", "", "", "first\n\nsecond\n\nhalf"]
