"""A failed exchange is in no saved turn, so the saved turns after it keep their own number (chat hunt, 2026-12-22).

Deleting a failed message counted every answer on screen and deleted the next saved exchange instead of it.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

STUBS = """
const calls = [];
const host = { children: [], querySelector: () => host.children[0] || null,
  querySelectorAll: (sel) => host.children.filter((n) => n.role === "assistant" && !(sel.includes(":not([data-unsaved])") && n.dataset.unsaved)) };
function mk(role, text) {
  const n = { role, text, dataset: {}, classList: { contains: (c) => c === "msg" || c === role }, querySelector: () => ({ textContent: text }),
    remove() { host.children = host.children.filter((x) => x !== n); },
    get previousElementSibling() { return host.children[host.children.indexOf(n) - 1] || null; },
    get nextElementSibling() { return host.children[host.children.indexOf(n) + 1] || null; } };
  return n;
}
let chatController = null;
const chatQueue = { busy: () => false };
const chatConv = { id: 7, turns: [] };
KINDS.forEach((bad, i) => {
  const asked = mk("user", "q" + i), answer = mk("assistant", "a" + i);
  asked.dataset.turn = String(chatConv.turns.length);
  if (bad) answer.dataset.unsaved = "1";
  else { answer.turnIndex = chatConv.turns.length; chatConv.turns.push({ question: "q" + i, answer: "a" + i }); }
  host.children.push(asked, answer);
});
const $ = () => host, none = () => {}, toast = none, dropChatBubble = (n) => n.remove();
const renderChatUsage = none, renderChatTurnCount = none, renderChatContextMeter = none, refreshFollowupVisibility = none, renderChatEmptyState = none, loadConversationList = none, restoreFocusTo = none, chatWriteRecord = none, voiceLine = none, newChatConversation = none;
const confirmDialog = async () => true, assistantMessageActions = { versionsOf: () => [] };
const apiJson = async (url, opts) => { calls.push([opts.method, url, opts.body ? JSON.parse(opts.body) : null]); return { turn: Number(url.split("/turns/")[1]) }; }; // the server names the turn it took
let sent = null;
const sendChatMessage = (q, o) => { sent = [q, Boolean(o.replaceLast)]; };
const done = () => console.log(JSON.stringify({ calls, sent, turns: chatConv.turns.map((t) => t.question), left: host.children.map((n) => n.text), index: host.children.map((n) => (n.role === "user" ? Number(n.dataset.turn) : n.turnIndex ?? null)) }));
"""


def _fn(name: str, file: str) -> str:
    source = (JS_DIR / file).read_text(encoding="utf-8")
    match = re.search(rf"^( *)(async )?function {name}\(.*?^\1\}}", source, re.S | re.M)
    assert match, f"{name} is gone"
    return match.group(0)


def _run(unsaved: list[bool], call: str) -> dict:
    kept = "questionForBubble.carried = () => ({}); questionForBubble.again = (sent, text) => [text, { ...sent }];"
    parts = [_fn("deleteChatTurn", "chat-turn.js")] + [_fn(n, "chat-edit.js") for n in ("regenerateFrom", "questionForBubble", "confirmRerun")]
    script = STUBS.replace("KINDS", json.dumps(unsaved)) + "\n".join(parts) + f"\n{kept}\nPromise.resolve({call}).then(done);"
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def test_deleting_a_failed_message_leaves_every_saved_turn():
    got = _run([False, True, False], "deleteChatTurn(host.children[3])")
    assert got["calls"] == []
    assert got["turns"] == ["q0", "q2"] and got["left"] == ["q0", "a0", "q2", "a2"]
    assert got["index"] == [0, 0, 1, 1]


def test_deleting_a_saved_message_after_a_failed_one_deletes_its_own_turn():
    got = _run([False, True, False, False], "deleteChatTurn(host.children[5])")
    assert got["calls"] == [["DELETE", "/conversations/7/turns/1", {"question": "q2"}]]
    assert got["turns"] == ["q0", "q3"]
    assert got["index"] == [0, 0, 1, None, 1, 1]


def test_regenerate_after_a_failed_message_cuts_at_its_own_turn():
    got = _run([True, False, False], "regenerateFrom(host.children[3])")
    assert got["calls"] == [["POST", "/conversations/7/truncate", {"from_turn": 1, "turn": 0, "question": "q1"}]]
    assert got["turns"] == ["q1"] and got["sent"] == ["q1", True]


def test_an_answer_the_server_never_saved_is_asked_again_as_a_new_turn():
    got = _run([False, True], "regenerateFrom(host.children[3])")
    assert got["calls"] == [] and got["sent"] == ["q1", False]
