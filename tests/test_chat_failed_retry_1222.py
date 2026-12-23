"""Try again after a failed send adds a turn; it never writes over the answer before it (chat hunt, 2026-12-22).

A question the server refused was on screen and in no saved turn, and Try again sent it as `replaceLast`,
so its answer was saved over the last good exchange, which was gone after a reload.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _fn(source: str, name: str) -> str:
    match = re.search(rf"^(async )?function {name}\(.*?^\}}", source, re.S | re.M)
    assert match, f"{name} is gone"
    return match.group(0)


def _retry(unsaved: list[bool], pressed: int) -> dict:
    """Press Try again in answer `pressed` of a thread whose answers are saved or not."""
    edit = (JS_DIR / "chat-edit.js").read_text(encoding="utf-8")
    script = f"""
const sent = [];
const host = {{ children: [], querySelectorAll: () => host.children.filter((n) => n.role === "assistant") }};
function mk(role, text) {{
  const n = {{ role, text, dataset: {{}}, classList: {{ contains: (c) => c === "msg" || c === role }}, querySelector: () => ({{ textContent: text }}),
    remove() {{ host.children = host.children.filter((x) => x !== n); }},
    get previousElementSibling() {{ return host.children[host.children.indexOf(n) - 1] || null; }} }};
  return n;
}}
{json.dumps(unsaved)}.forEach((bad, i) => {{
  const answer = mk("assistant", "a" + i);
  if (bad) answer.dataset.unsaved = "1";
  host.children.push(mk("user", "q" + i), answer);
}});
const $ = () => host, toast = () => {{}}, dropChatBubble = (n) => n.remove();
const chatQueue = {{ busy: () => false }};
let lastChatQuestion = "q{len(unsaved) - 1}";

const regenerateLastAnswer = {{}}, assistantMessageActions = {{ versionsOf: () => [] }};
const sendChatMessage = (q, o = {{}}) => sent.push([q, Boolean(o.replaceLast), Boolean(o.skipUserBubble)]);
{_fn(edit, "questionForBubble")}
questionForBubble.carried = () => ({{}});
questionForBubble.again = (sent, text) => [text, {{ ...sent }}];
{_fn(edit, "confirmRerun")}
{_fn(edit, "regenerateLast")}
regenerateLast(host.querySelectorAll()[{pressed}]).then(() => console.log(JSON.stringify({{ sent, left: host.children.map((n) => n.text) }})));
"""
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def test_a_failed_question_asked_again_is_a_new_turn():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    got = _retry([False, True], 1)
    assert got["sent"] == [["q1", False, True]]


def test_a_saved_answer_asked_again_replaces_itself():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    got = _retry([False, False], 1)
    assert got["sent"] == [["q1", True, True]]


def test_try_again_further_up_asks_its_own_question_not_the_last_one():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    got = _retry([False, True, False], 1)
    assert got["sent"] == [["q1", False, False]]
    assert got["left"] == ["q0", "a0", "q2", "a2"]


def _unanswered(checkpointed: bool, reached: bool = False) -> dict:
    after = (JS_DIR / "chat-turn-after.js").read_text(encoding="utf-8")
    start = after.index("    async unanswered(t) {")
    body = after[start : after.index("\n    },\n", start)] + "\n}"
    script = f"""
let saved = 0;
const Kit = {{ chatSendTurn: {{ stage: {{ persist: async () => saved++, checkpointTurn: async (t) => {{ t.checkpointed = {str(reached).lower()}; }}, {body} }} }} }};
const t = {{ bubble: {{ dataset: {{}} }}, checkpointed: false }};
t.checkpointRun = Promise.resolve().then(() => (t.checkpointed = {str(checkpointed).lower()}));
Kit.chatSendTurn.stage.unanswered(t).then(() => console.log(JSON.stringify({{ saved, unsaved: t.bubble.dataset.unsaved || "" }})));
"""
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def test_a_failure_the_server_never_got_is_marked_and_one_it_has_keeps_its_row():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    assert _unanswered(False) == {"saved": 0, "unsaved": "1"}
    assert _unanswered(True) == {"saved": 1, "unsaved": ""}


def test_a_failed_question_is_saved_when_the_server_can_be_reached():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    assert _unanswered(False, reached=True) == {"saved": 1, "unsaved": ""}, "the question was gone once another chat was opened"
