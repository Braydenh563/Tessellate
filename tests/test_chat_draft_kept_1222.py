"""A half-typed message survives what else is pressed (chat hunt, 2026-12-22).

Regenerate, a chip for the next question, Rewrite this shorter and every other button that sends its own words emptied the box, so
a message being written was lost without a word.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_only_the_words_that_were_sent_leave_the_box():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    keep = re.search(r"^    (keepDraft\(preset, opts, input, typed\) \{.*?^    \}),", (JS_DIR / "chat-turn-after.js").read_text(encoding="utf-8"), re.S | re.M).group(1)
    script = f"""globalThis.window = globalThis;
const chatTidyTyped = (t) => t.trim();
window.renderChatNudge = {{ taken: "tidy my notes" }};
const stage = {{ {keep} }};
const kept = (preset, box) => Boolean(stage.keepDraft(preset, {{}}, {{ value: box }}, (preset ?? box).trim()).keepBox);
console.log(JSON.stringify([kept(undefined, "typed"), kept("chip", "half typed"), kept("same", " same "), kept("chip", " "), kept("Tidy", "tidy my notes")]));"""
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    #: Typed and sent, a chip over a draft, a chip that says the draft, an empty box, the skill offered for the draft.
    assert got == [False, True, False, False, False]


def test_every_send_asks_and_the_nudge_names_its_draft():
    """Read from source: the wiring between files, which only a browser would run end to end."""
    turn = (JS_DIR / "chat-turn.js").read_text(encoding="utf-8")
    assert "opts = chatSendTurn.stage.keepDraft(preset, opts, input, typed);" in turn
    assert "renderChatNudge.taken = text.trim()" in (JS_DIR / "chat-nudge.js").read_text(encoding="utf-8")
