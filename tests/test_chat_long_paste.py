"""A message over the 20,000 character limit is named, kept, and can become a note (audit 1028 E8)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR
from tests._app_js import with_pieces

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


#: The limit has one home: `chatTooLong.most`.
MOST = re.compile(r"^chatTooLong\.most = 2e4;$", re.M)


def _fn(source: str, name: str) -> str:
    match = re.search(rf"^function {name}\(.*?^\}}", source, re.S | re.M)
    assert match, f"{name} is gone"
    return match.group(0)


def test_the_too_long_message_keeps_the_draft_and_offers_a_note():
    edit = (JS_DIR / "chat-edit.js").read_text(encoding="utf-8")
    script = f"""
const text = "x".repeat(25000);
const box = {{ value: text, dispatchEvent() {{}} }};
const $ = () => box;
const out = {{ posts: [], sent: null, said: null, label: null }};
let act = null;
const toastAction = (m, l, f) => {{ out.said = m; out.label = l; act = f; }};
const toast = () => {{}};
const apiJson = async (u, o) => {{ out.posts.push([u, JSON.parse(o.body).content.length]); return {{ id: 9 }}; }};
const sendChatMessage = (q, o) => {{ out.sent = [q, o]; }};
{_fn(edit, "chatTooLong")}
{re.search(r"^chatTooLong[.]most = .*$", edit, re.M).group(0)}
chatTooLong(text, true);
out.draftKept = box.value.length;
act().then(() => process.stdout.write(JSON.stringify({{ ...out, afterSave: box.value.length }})));
"""
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert "25,000" in got["said"] and "20,000" in got["said"]
    assert "!" not in got["said"] and chr(0x2014) not in got["said"]
    assert got["label"] == "Save as a note and ask about it"
    assert got["draftKept"] == 25000  # nothing cleared by showing the message
    assert got["posts"] == [["/entries", 25000]]
    assert got["sent"][1] == {"noteIds": [9]}
    assert got["afterSave"] == 0


def test_send_checks_the_length_before_anything_is_cleared():
    attach = with_pieces("chat-attach.js")
    guard = attach.index("question.length > 2e4")
    assert guard < attach.index("lastChatQuestion = question;")


def test_an_edit_over_the_limit_is_refused_before_the_chat_is_cut():
    """Edit and resend cut the saved chat, dropped the later bubbles, and only
    then sent: a 25,000-character edit lost the turns after it and was refused
    (W1 A4). The length is checked before the truncate."""
    body = _fn((JS_DIR / "chat-edit.js").read_text(encoding="utf-8"), "editAndResend")
    guard = body.index("edited.length > chatTooLong.most")
    assert guard < body.index("/truncate") and guard < body.index("dropChatBubble")
