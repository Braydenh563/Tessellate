"""Rewrite this shorter rewrites the answer it was pressed on (chat hunt, 2026-12-22).

On an answer further up, it and Explain it more simply asked for "your last answer", so another one came back shorter.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_an_earlier_answer_is_quoted_and_the_last_one_is_only_named():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    kit = (JS_DIR / "answer-kit.js").read_text(encoding="utf-8")
    rewrite = re.search(r"^  function rewriteAnswerWith\(.*?^  \}", kit, re.S | re.M).group(0)
    script = f"""const sent = [], first = {{ answerText: "about owls" }}, last = {{ answerText: "about bees" }};
const $ = () => ({{ querySelectorAll: () => [first, last] }}), chatQueue = {{ busy: () => false }}, sendChatMessage = (q, o) => sent.push([q, o.displayText]);
{rewrite}
rewriteAnswerWith("Rewrite your last answer.", "Shorter.", first); rewriteAnswerWith("Rewrite your last answer.", "Shorter.", last);
console.log(JSON.stringify(sent));"""
    earlier, latest = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert earlier == ["Rewrite this earlier answer of yours.\n\n<<<\nabout owls\n>>>", "Shorter."]
    assert latest == ["Rewrite your last answer.", "Shorter."]


def test_both_buttons_say_which_answer():
    """Read from source: the wiring between files, which only a browser would run end to end."""
    turn = (JS_DIR / "chat-turn.js").read_text(encoding="utf-8")
    calls = re.findall(r"rewriteAnswerWith\(.*?\n          \)", turn, re.S)
    assert len(calls) == 2 and all(call.rstrip(" )\n").endswith("bubble") for call in calls)
