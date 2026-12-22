"""Messages waiting in one chat stay with it (chat hunt, 2026-12-22).

Queued under an answer still being written, they were listed in the next chat opened and sent there.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_waiting_message_goes_only_where_it_was_written():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    spec = re.search(r"^const chatQueue = \{.*?^\};", (JS_DIR / "chat.js").read_text(encoding="utf-8"), re.S | re.M).group(0)
    more = re.search(r"^  Object\.assign\(chatQueue, \{.*?^  \}\);", (JS_DIR / "chat-turn-after.js").read_text(encoding="utf-8"), re.S | re.M).group(0)
    queue = re.search(r"^function composerQueue\(.*?^\}", (JS_DIR / "palette-boot.js").read_text(encoding="utf-8"), re.S | re.M).group(0)
    release = re.search(r"^function releaseChatComposer\(.*?^\}", (JS_DIR / "chat-attach.js").read_text(encoding="utf-8"), re.S | re.M).group(0)
    script = f"""globalThis.window = globalThis;
var stop = false, sent = [], chatController = null, chatStreaming = null, attachedDocuments = [], chatWeb = {{}}, chatConv = {{ id: null, turns: [] }};
const $ = () => ({{ textContent: "", classList: {{ contains: () => !stop, remove() {{}} }} }});
const ensureModule = async () => false;
const sendChatMessage = (text) => sent.push([chatConv.id, text]);
{spec}
{more}
{queue}
{release}
composerQueue("chat", chatQueue);
const a = chatConv, said = [];
stop = true; chatQueue.live.set(a, {{}}); chatQueue.take("for a");
releaseChatComposer(); stop = false; chatConv = {{ id: 9, turns: [] }}; chatQueue.enter();
said.push([...chatQueue.items]); chatQueue.next();
releaseChatComposer(); stop = true; chatConv = a; chatQueue.enter();
said.push([[...chatQueue.items], chatQueue.held]);
releaseChatComposer(); a.id = 5; chatQueue.live.clear(); stop = false; chatConv = {{ id: 5, turns: [] }}; chatQueue.enter();
said.push([[...chatQueue.items], chatQueue.held]); chatQueue.next();
console.log(JSON.stringify({{ said, sent }}));"""
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert got == {"said": [[], [["for a"], False], [["for a"], True]], "sent": []}


def test_the_chat_opened_takes_its_waiting_messages_back():
    """Read from source: the wiring between files, which only a browser would run end to end."""
    body = (JS_DIR / "chat-list.js").read_text(encoding="utf-8").split("async function openConversation(")[1]
    assert body.index("releaseChatComposer();") < body.index("if (live) chatConv = live.conv;") < body.index("chatQueue.enter();")
