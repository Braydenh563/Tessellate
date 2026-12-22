"""Source text: the last test only, the send needs the whole page to run.

A message with an upload is sent once, into the chat it was written in (chat hunt, 2026-12-22).

While a picture was uploading, a second Enter uploaded and sent the same message again (two turns, two copies), and
opening another chat meanwhile put the message there.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR, app_js_text


def _upload(steps: str) -> dict:
    stage = re.search(r"^    async (upload\(opts, input, status, importFiles\) \{.*?^    \}),", (JS_DIR / "chat-turn-after.js").read_text(encoding="utf-8"), re.S | re.M).group(1)
    script = f"""globalThis.window = globalThis;
var chatConv = {{ id: 1 }}, chatQueue = {{ finishing: new Set() }}, attachedImages = [{{ file: 1 }}], attachedDocuments = [], said = [], fails = false;
const autoGrow = () => {{}}, resetChatNudge = () => {{}}, toast = (t) => said.push(t), voiceLine = (...a) => a.join(" ");
const Kit = {{ commitStagedImages: () => new Promise((go, no) => setTimeout(() => (fails ? no(new Error("too large")) : (attachedImages[0].id = 7, go())), 20)) }};
const input = {{ value: "look" }}, status = {{ textContent: "" }}, stage = {{ async {stage} }};
(async () => {{
  const out = {{}};
  {steps}
  console.log(JSON.stringify({{ ...out, box: input.value, status: status.textContent, waiting: chatQueue.finishing.size, said }}));
}})();"""
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def test_the_chat_is_busy_and_the_box_empty_while_it_uploads():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    got = _upload("const p = stage.upload({}, input, status); out.mid = [input.value, chatQueue.finishing.has(chatConv)]; out.sent = await p;")
    assert got == {"mid": ["", True], "sent": True, "box": "", "status": "", "waiting": 0, "said": []}


def test_leaving_the_chat_or_a_failed_upload_gives_the_words_back():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    left = _upload("const p = stage.upload({}, input, status); chatConv = { id: 2 }; input.value = 'more'; out.sent = await p;")
    assert left["sent"] is False and left["box"] == "look\nmore" and left["waiting"] == 0 and "not sent" in left["said"][0]
    failed = _upload("fails = true; out.sent = await stage.upload({}, input, status);")
    assert failed["sent"] is False and failed["box"] == "look" and failed["said"] == ["too large"]


def test_the_send_waits_on_that_stage():
    """Read from source: the wiring between files, which only a browser would run end to end."""
    assert "if (!(await chatSendTurn.stage.upload(opts, input, status, importFiles))) return { done: true };" in app_js_text()
