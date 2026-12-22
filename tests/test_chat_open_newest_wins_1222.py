"""The last chat asked for is the one that opens (chat hunt, 2026-12-22).

Click a chat that is slow to load, then another: the second opened, and the first took the screen from it when it
arrived. New chat pressed meanwhile was taken over the same way.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_slow_chat_does_not_take_the_screen_back():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    read = re.search(r"^openConversation\.read = .*?^\};", (JS_DIR / "chat-list.js").read_text(encoding="utf-8"), re.S | re.M).group(0)
    release = re.search(r"^function releaseChatComposer\(.*?^\}", (JS_DIR / "chat-attach.js").read_text(encoding="utf-8"), re.S | re.M).group(0)
    script = f"""globalThis.window = globalThis;
var chatQueue = {{ finishing: new Set(), live: new Map(), leave() {{}} }}, chatWeb = {{}}, attachedDocuments = [], chatController = null, chatStreaming = null;
const $ = () => ({{ classList: {{ remove() {{}} }} }});
const ensureModule = async () => true, isStreamingConversation = () => false, openConversation = {{}};
const apiJson = (path) => new Promise((go) => setTimeout(() => go({{ id: Number(path.split("/").at(-1)) }}), path.endsWith("/1") ? 40 : 5));
{release}
{read}
(async () => {{
  const both = await Promise.all([openConversation.read(1), openConversation.read(2)]);
  const slow = openConversation.read(1);
  releaseChatComposer(); // New chat
  console.log(JSON.stringify([...both.map((r) => r && r.id), await slow]));
}})();"""
    assert json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout) == [None, 2, None]
