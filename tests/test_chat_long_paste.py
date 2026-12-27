"""A message over the 20,000 character limit is named, kept, and can become a note (audit 1028 E8)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR
from tests._app_js import with_pieces
from tests._js_run import function, run

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _fn(source: str, name: str) -> str:
    match = re.search(rf"^function {name}\(.*?^\}}", source, re.S | re.M)
    assert match, f"{name} is gone"
    return match.group(0)


def test_the_too_long_message_keeps_the_draft_and_offers_a_note():
    edit = (JS_DIR / "chat-edit.js").read_text(encoding="utf-8")
    script = f"""
const prefs = {{ limits: {{ question_max: 20000 }} }};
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
    guard = attach.index("question.length > prefs.limits.question_max")
    assert guard < attach.index("lastChatQuestion = question;")


def test_an_edit_over_the_limit_is_refused_before_the_chat_is_cut():
    """Edit and resend cut the saved chat, dropped the later bubbles, and only
    then sent: a 25,000-character edit lost the turns after it and was refused
    (W1 A4). Save is pressed here with a long edit, and with a short one to show
    the same stand-ins do reach the cut."""
    stands = """
    const calls = [], made = [];
    const node = (tag) => {
      const n = { tag, on: {}, dataset: {}, value: "", textContent: "", classList: { add() {}, remove() {}, contains: () => false },
        append() {}, appendChild() {}, setAttribute() {}, setSelectionRange() {}, after() {}, focus() {},
        remove() {}, querySelector: () => null, addEventListener: (type, fn) => { n.on[type] = fn; } };
      made.push(n);
      return n;
    };
    const document = { createElement: node };
    const bubble = Object.assign(node("div"), { dataset: { turn: "0" } });
    bubble.querySelector = (selector) => (selector === ".msg-edit" ? null : node("div"));
    const $ = () => ({ querySelectorAll: () => [bubble] });
    const chatQueue = { busy: () => false }, chatConv = { id: 7, private: true, turns: [] }, prefs = { limits: { question_max: 20000 } };
    const toast = () => {}, voiceLine = () => "", autoGrow = () => {}, loadConversationList = () => {}, chatWriteRecord = () => {};
    const confirmRerun = async () => true, chatTooLong = (text) => calls.push(["too long", text.length]);
    const apiJson = async (url) => { calls.push(["post", url]); return {}; };
    const dropChatBubble = () => calls.push(["drop"]), sendChatMessage = async () => calls.push(["send"]);
    const assistantMessageActions = { versionsOf: () => [] }, questionForBubble = { carried: () => ({}), again: (words) => [words, {}] };
    """
    seen = run(function("chat-edit.js", "editAndResend"), stands, """
    editAndResend(bubble, "the question");
    const box = made.find((n) => n.tag === "textarea"), save = made.find((n) => n.textContent === "Save & resend");
    box.value = "x".repeat(25000);
    await save.on.click();
    const long = calls.splice(0);
    box.value = "a shorter question";
    await save.on.click();
    return [long, calls];
    """)
    assert seen[0] == [["too long", 25000]]
    assert seen[1] == [["post", "/conversations/7/truncate"], ["drop"], ["send"]]
