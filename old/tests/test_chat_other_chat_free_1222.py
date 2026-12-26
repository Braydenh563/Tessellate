"""A chat is free while another one is answered (chat hunt, 2026-12-22).

With an answer still coming in one chat, the messages of any other could not be edited, deleted or asked again: Edit
and Delete did nothing at all, and Regenerate said to wait for an answer that was not there.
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
def test_leaving_lets_go_of_the_turn_and_a_lock_stops_every_one():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    release = re.search(r"^function releaseChatComposer\(.*?^\}", _js("chat-attach.js"), re.S | re.M).group(0)
    spec = re.search(r"^const chatQueue = \{.*?^\};", _js("chat.js"), re.S | re.M).group(0)
    more = re.search(r"^  Object\.assign\(chatQueue, \{.*?^  \}\);", _js("chat-turn-after.js"), re.S | re.M).group(0)
    script = f"""globalThis.window = globalThis;
var stopped = 0, said = [], attachedDocuments = [], chatWeb = {{}}, chatConv = {{ id: 1 }}, chatTimerBox = null;
var chatController = {{ abort: () => stopped++ }}, chatStreaming = {{ conv: chatConv, title: "A", controller: chatController }};
const el = {{ classList: {{ add() {{}}, remove() {{}} }}, removeAttribute() {{}} }}, $ = () => el, show = () => {{}}, hide = () => {{}}, toast = (t) => said.push(t);
{spec}
{more}
Object.assign(chatQueue, {{ items: [], show() {{}} }}).live.set(chatConv, chatStreaming);
{release}
releaseChatComposer();
const free = [chatController, chatStreaming, chatQueue.live.size, stopped, said.length];
chatQueue.items = ["waiting"]; chatQueue.drop();
console.log(JSON.stringify([free, stopped, chatQueue.items]));"""
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert got == [[None, None, 1, 0, 1], 1, []]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_edit_and_delete_say_why_they_wait():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    edit = re.search(r"^function editAndResend\(.*?^\}", _js("chat-edit.js"), re.S | re.M).group(0)
    delete = re.search(r"^  async function deleteChatTurn\(.*?^  \}", _js("chat-turn.js"), re.S | re.M).group(0)
    script = f"""const said = [], toast = (t) => said.push(t), chatQueue = {{ busy: () => true }};
{edit}
{delete}
editAndResend({{}}, "q"); deleteChatTurn({{}}); console.log(JSON.stringify(said));"""
    said = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert said == ["Wait for the current answer to finish."] * 2
