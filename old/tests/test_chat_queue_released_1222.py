"""The chat takes the next message after any turn (chat hunt, 2026-12-22).

A turn that rewrote its options (Plan mode, a selection or a web page attached) never said its save was over, so every
later message in that chat was queued under an answer that had ended, for good.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_turn_that_copied_its_options_still_frees_the_chat():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    send = re.search(r"^async function sendChatMessage\(.*?^\}", (JS_DIR / "chat-attach.js").read_text(encoding="utf-8"), re.S | re.M).group(0)
    after = (JS_DIR / "chat-turn-after.js").read_text(encoding="utf-8")
    marks = "\n".join(line for line in after.split("    teardown(t) {")[1].split("live.delete")[0].splitlines() if "inishing" in line and "//:" not in line)
    script = f"""const chatConv = {{ id: 1 }}, convRef = chatConv, sent = [];
const chatQueue = {{ items: [], held: false, finishing: new Set(), busy: () => chatQueue.finishing.has(chatConv), take: (t) => chatQueue.items.push(t), next() {{}} }};
const $ = () => ({{ value: "" }}), ensureModule = async () => true, chatTidyTyped = (t) => t;
async function chatSendTurn(preset, given) {{
  const opts = {{ ...given, displayText: preset }};
  sent.push(preset);
  {marks}
}}
{send}
(async () => {{
  await sendChatMessage("one"); await sendChatMessage("two");
  console.log(JSON.stringify({{ sent, queued: chatQueue.items }}));
}})();"""
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert got == {"sent": ["one", "two"], "queued": []}
