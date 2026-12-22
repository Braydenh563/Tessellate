"""Deleting a chat ends the answer being written for it (chat hunt, 2026-12-22).

It went on: "Still answering in ...: the reply will appear there" stood over a chat that was gone, and its end said the
turn could not be saved. A waiting message then went into the next chat.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


def _js(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_only_the_deleted_chats_answer_is_stopped_and_it_saves_nothing():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    methods = re.search(r"^  Object\.assign\(chatQueue, \{.*?^  \}\);", _js("chat-turn-after.js"), re.S | re.M).group(0)
    checkpoint = re.search(r"^    (async writeCheckpoint\(t\) \{.*?^    \}),", _js("chat-turn-after.js"), re.S | re.M).group(1)
    undo = re.search(r"^function chatDeleteUndo\(.*?^\}", _js("chat-attach.js"), re.S | re.M).group(0)
    script = f"""const stopped = [], wrote = [], chatConv = {{ id: 5 }}, chatWriteRecord = () => {{}};
const chatQueue = {{ items: ["waiting"], live: new Map() }}, savedPersona = () => null, apiJson = async (path) => wrote.push(path);
{methods}
{undo}
const turns = [5, 6].map((id) => {{ const conv = id === 5 ? chatConv : {{ id }}; const turn = {{ conv, controller: {{ abort: () => stopped.push(id) }} }}; chatQueue.live.set(conv, turn); return turn; }});
chatDeleteUndo({{ restore: {{ id: 5, title: "t" }} }});
const stage = {{ {checkpoint} }};
const none = [];
stage.writeCheckpoint({{ question: "q", opts: {{}}, toolEvents: none, sentImages: none, sentDocuments: none, sentFiles: none, sentMediaFiles: none, sentAttachments: none, sentBoards: none,
  timeline: {{ text: () => "a", thinkingText: () => "", serialise: () => [] }}, convRef: chatConv, viewing: () => false }})
  .then(() => console.log(JSON.stringify({{ stopped, wrote, items: chatQueue.items, quiet: turns.map((t) => Boolean(t.announced)) }})));"""
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert got == {"stopped": [5], "wrote": [], "items": [], "quiet": [True, False]}


def test_the_answer_is_ended_before_the_new_chat_opens():
    """Read from source: the wiring between files, which only a browser would run end to end."""
    gone = _js("chat-attach.js").split("async function deleteCurrentChat(")[1].split("\n}\n")[0]
    assert gone.index("chatDeleteUndo(gone)") < gone.rindex("newChatConversation();")
