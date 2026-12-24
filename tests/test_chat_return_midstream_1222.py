"""Coming back to the thread still being answered shows its turn once, with Stop (chat hunt, 2026-12-22).

The question was drawn twice with an empty answer between, Send stood where Stop belongs, and the turn never learned
it was on screen again: its answer was missing from the next question's history.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

HARNESS = """
const shown = { "chat-send": true, "chat-stop": false };
const pane = { children: [], replaceChildren() { pane.children = []; }, appendChild(n) { pane.children.push(n); }, setAttribute() {}, removeAttribute() {}, querySelectorAll: () => [] };
const el = () => ({ classList: { add() {}, remove() {} }, dataset: {} });
const scope = {
  JSON, Promise, Array, Number, Math, String, Boolean, Object, setTimeout, console,
  chatConv: { id: 1, turns: [] }, chatController: null, chatStreaming: null, lastChatQuestion: "other", chatSummary: null,
  chatQueue: { finishing: new Set(), live: new Map(), enter() {} },
  $: (id) => (id === "chat-messages" ? pane : el()),
  show: (id) => (shown[id] = true), hide: (id) => (shown[id] = false),
  ensureModule: async () => true, releaseChatComposer: Object.assign(() => {}, {}), chatLeaveHeld: () => false, lazyScript: async () => {},
  apiJson: async () => READS.shift(),
  addBubble: (role, text) => (pane.children.push({ text }), {}),
  replaySavedAssistantMessage: (m, q) => { pane.children.push({ text: m.content }); scope.chatConv.turns.push({ question: q, answer: m.content }); },
  ChatTurnKit: { mountChatTimer: (b) => (scope.timed = b.text) },
};
const own = ["READS", "pane", "shown", "scope", "live"];
const world = new Proxy(scope, { has: (o, k) => !own.includes(k), get: (o, k) => (k in o ? o[k] : k === Symbol.unscopables ? undefined : Object.assign(() => {}, { current() {} })) });
"""


def _open(before: str, reads: list[dict]) -> dict:
    kit = (JS_DIR / "answer-kit.js").read_text(encoding="utf-8")
    parts = [re.search(rf"^  function {n}\(.*?^  \}}", kit, re.S | re.M).group(0) for n in ("isStreamingConversation", "reattachStreamingTurn")]
    chat_list = (JS_DIR / "chat-list.js").read_text(encoding="utf-8")
    parts.append(re.search(r"^openConversation\.read = .*?^\};", chat_list, re.S | re.M).group(0))
    parts.append(re.search(r"^openConversation\.earlier = .*?^\};", chat_list, re.S | re.M).group(0))
    parts.append(re.search(r"^async function openConversation\(.*?^\}", chat_list, re.S | re.M).group(0))
    script = (
        f"const READS = {json.dumps(reads)};\n"
        + HARNESS
        + "with (world) {\n"
        + "\n".join(parts)
        + f"""
const live = {{ conv: {{ id: 5, turns: [{{ question: "q0", answer: "a0" }}] }}, question: "asked now", nodes: [{{ text: "q now" }}, {{ text: "a now" }}], controller: {{}}, replaces: false }};
scope.isStreamingConversation = isStreamingConversation; scope.reattachStreamingTurn = reattachStreamingTurn;
(async () => {{
  {before}
  await openConversation(5);
  console.log(JSON.stringify({{ pane: pane.children.map((n) => n.text), shown, same: scope.chatConv === live.conv, turns: scope.chatConv.turns, last: scope.lastChatQuestion, stops: scope.chatController === live.controller, timed: scope.timed || "" }}));
}})();
}}"""
    )
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def _row(*pairs: tuple[str, str]) -> dict:
    return {"id": 5, "title": "T", "messages": [m for q, a in pairs for m in ({"role": "user", "content": q}, {"role": "assistant", "content": a})]}


def test_the_turn_in_flight_is_drawn_once_and_can_be_stopped():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    half = _row(("q0", "a0"), ("asked now", ""))
    got = _open("scope.chatQueue.live.set(live.conv, live);", [half])
    assert got["pane"] == ["q0", "a0", "q now", "a now"]
    assert got["shown"] == {"chat-send": False, "chat-stop": True}
    assert got["same"] and got["stops"] and got["last"] == "asked now" and got["timed"] == "a now"
    assert got["turns"] == [{"question": "q0", "answer": "a0"}]


def test_an_answer_asked_again_leaves_out_the_one_it_replaces():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    got = _open("live.replaces = true; scope.chatQueue.live.set(live.conv, live);", [_row(("q0", "a0"))])
    assert got["pane"] == ["q now", "a now"]


def test_an_answer_that_ended_while_the_chat_was_read_is_read_again():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    before = """scope.chatQueue.live.set(live.conv, live);
  const read = scope.apiJson;
  scope.apiJson = async () => {
    if (scope.chatQueue.live.size) {
      scope.chatQueue.live.clear();
      scope.chatQueue.finishing.add(live.conv);
      setTimeout(() => scope.chatQueue.finishing.clear(), 20);
    }
    return read();
  };"""
    got = _open(before, [_row(("asked now", "")), _row(("asked now", "whole"))])
    assert got["pane"] == ["asked now", "whole"] and got["shown"]["chat-send"]
