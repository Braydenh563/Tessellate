"""Asking a question again takes along what it was asked with (chat hunt, 2026-12-22).

Regenerate from here and Edit sent the words alone: the note, picture or file attached to the question was not read,
and the saved question lost it. What was staged for the next message went out instead.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

EDIT = (JS_DIR / "chat-edit.js").read_text(encoding="utf-8")
CARDS = [
    {"kind": "image", "id": 1},
    {"kind": "document", "id": 2},
    {"kind": "diagram", "id": 3},
    {"kind": "file", "id": 4},
    {"kind": "file", "id": 5, "store": "media"},
    {"kind": "note", "id": 6},
    {"kind": "map", "id": 7},
]


def _fn(name: str) -> str:
    return re.search(rf"^(?:async )?function {name}\(.*?^\}}", EDIT, re.S | re.M).group(0)


#: `questionForBubble.again` and `.carried`, the two readers of what a question went out with.
_KEPT = "\n".join(re.findall(r"^questionForBubble\.\w+ = .*?^\};", EDIT, re.S | re.M))


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_question_goes_out_with_everything_it_carried():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    carried = _KEPT
    script = f"""
const sent = [], host = {{ children: [], querySelectorAll: () => host.children.filter((n) => n.role === "assistant") }};
const mk = (role, more) => {{ const n = {{ role, dataset: {{ sent: "q" }}, ...more, classList: {{ contains: (c) => c === "msg" || c === role }}, remove() {{}},
  get previousElementSibling() {{ return host.children[host.children.indexOf(n) - 1] || null; }} }}; return n; }};
host.children.push(mk("user", {{ attachments: {json.dumps(CARDS)} }}), mk("assistant", {{ dataset: {{}} }}));
const $ = () => host, toast = () => {{}}, dropChatBubble = () => {{}}, lastChatQuestion = "q", chatConv = {{ id: null, turns: [] }}, chatController = null, chatQueue = {{ busy: () => false }};
const regenerateLastAnswer = {{}}, assistantMessageActions = {{ versionsOf: () => [] }}, sendChatMessage = (q, o) => sent.push(o);
{_fn("questionForBubble")}
{carried}
{_fn("confirmRerun")}
{_fn("regenerateFrom")}
{_fn("regenerateLast")}
(async () => {{
  await regenerateFrom(host.children[1]);
  host.children[0].sent = {{ noteIds: [80] }}; // asked in this visit: the ids the send took
  await regenerateLast();
  console.log(JSON.stringify(sent));
}})();"""
    from_here, last = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    ids = {k: from_here[k] for k in ("imageMediaIds", "documentIds", "fileIds", "mediaFileIds", "noteIds", "boardIds")}
    assert ids == {"imageMediaIds": [1], "documentIds": [2, 3], "fileIds": [4], "mediaFileIds": [5], "noteIds": [6], "boardIds": [7]}
    assert last["noteIds"] == [80]


def test_an_edited_question_carries_them_too():
    """Read from source: the wiring between files, which only a browser would run end to end."""
    assert "questionForBubble.again(questionForBubble.carried(bubble), bubble.dataset.sent, edited)" in EDIT.split("function editAndResend(")[1].split("\n}\n")[0]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_skill_run_or_a_selection_is_asked_again_whole():
    """L-chat-3243: the words shown went out alone, without the skill or the selected text."""
    carried = _KEPT
    script = f"""
const sent = [], host = {{ children: [], querySelectorAll: () => host.children.filter((n) => n.role === "assistant") }};
const mk = (role, more) => {{ const n = {{ role, dataset: {{ sent: "shown" }}, ...more, classList: {{ contains: (c) => c === "msg" || c === role }}, remove() {{}},
  get previousElementSibling() {{ return host.children[host.children.indexOf(n) - 1] || null; }} }}; return n; }};
const rerun = {{ skill: "Weekly review", skillInputs: {{ week: "1" }}, modelText: "shown plus the selection", displayText: "shown" }};
host.children.push(mk("user", {{ sent: {{ noteIds: [], rerun }} }}), mk("assistant", {{ dataset: {{}} }}));
const $ = () => host, toast = () => {{}}, dropChatBubble = () => {{}}, lastChatQuestion = "shown plus the selection", chatConv = {{ id: null, turns: [] }}, chatQueue = {{ busy: () => false }};
const regenerateLastAnswer = {{}}, assistantMessageActions = {{ versionsOf: () => [] }}, sendChatMessage = (q, o) => sent.push([q, o.skill, o.skillInputs, o.displayText]);
{_fn("questionForBubble")}
{carried}
{_fn("confirmRerun")}
{_fn("regenerateFrom")}
{_fn("regenerateLast")}
(async () => {{ await regenerateFrom(host.children[1]); await regenerateLast(); console.log(JSON.stringify(sent)); }})();"""
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert out == [["shown plus the selection", "Weekly review", {"week": "1"}, "shown"]] * 2
