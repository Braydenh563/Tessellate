"""A long answer is read from its start (audit b1, 2026-12-22).

Source text run in node against stubs, not in a browser (measured there: at 1440 the 1,181px answer's
top was at -560px when it finished, at 390 at -1,320px): the pane follows the end only until the asked
question reaches its top, then holds still.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest
from tests._app_js import with_pieces

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _follow_code() -> str:
    source = with_pieces("chat-agent.js")
    start = source.index("const SCROLL_STICK_SLACK")
    return source[start : source.index('//: **The "still writing" pill', start)]


STUBS = """
let chatController = null, chatStreaming = true;
const markAppScroll = () => {};
globalThis.performance = { now: () => 0 };
function node(cls, at, height) {
  return { classList: { contains: (c) => cls.split(" ").includes(c) }, at, height, previousElementSibling: null, nextElementSibling: null,
    getBoundingClientRect() { return { top: this.at - this.pane.scrollTop, height: this.height }; } };
}
function pane(view) {
  const p = { id: "chat-messages", dataset: {}, top: 0, clientHeight: view, kids: [],
    get scrollTop() { return this.top; }, set scrollTop(v) { this.top = Math.max(0, Math.min(v, this.scrollHeight - view)); },
    addEventListener() {}, getBoundingClientRect() { return { top: 0, height: view }; },
    add(cls, height) {
      const n = node(cls, this.scrollHeight, height); n.pane = this;
      const last = this.kids[this.kids.length - 1];
      if (last) { n.previousElementSibling = last; last.nextElementSibling = n; }
      this.kids.push(n); return n;
    },
    get scrollHeight() { return this.kids.reduce((sum, n) => sum + n.height, 0); },
    get lastElementChild() { return this.kids[this.kids.length - 1] || null; } };
  return p;
}
"""


def _run(body: str) -> dict:
    script = STUBS + _follow_code() + body
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_the_pane_holds_at_the_question_while_a_long_answer_is_written():
    out = _run("""
const p = pane(500), out = {};
p.add("msg assistant", 600);
p.add("msg user", 60);
const reply = p.add("msg assistant", 100);
keepAtBottom(p); out.short = p.scrollTop;          // fits: follows the end
reply.height = 1200; keepAtBottom(p); out.long = p.scrollTop;
chatStreaming = false; reply.height = 1300; keepAtBottom(p); out.settled = p.scrollTop; // the foot arrives
console.log(JSON.stringify(out));
""")
    assert out["short"] == 260  # the end: 760 - 500
    assert out["long"] == 592  # the question (at 600), less the 8px of air
    assert out["settled"] == 592


def test_a_saved_chat_still_opens_at_its_end_and_a_tall_question_shows_its_answer():
    out = _run("""
const p = pane(500), out = {};
chatStreaming = false;
p.add("msg user", 60); p.add("msg assistant", 1200);
keepAtBottom(p); out.saved = p.scrollTop;
const q = pane(500);
chatStreaming = true;
q.add("msg user", 900); q.add("msg assistant", 1200);
keepAtBottom(q); out.tall = q.scrollTop;
console.log(JSON.stringify(out));
""")
    assert out["saved"] == 760
    assert out["tall"] == 700  # 40% of the view keeps the question's end, the answer under it


def test_going_to_the_end_lifts_the_hold_for_that_question():
    out = _run("""
const p = pane(500), out = {};
p.add("msg user", 60); const reply = p.add("msg assistant", 1200);
keepAtBottom(p); out.held = p.scrollTop;
liftAnswerHold(p); keepAtBottom(p); out.lifted = p.scrollTop;
reply.height = 1400; keepAtBottom(p); out.still = p.scrollTop;
p.add("msg user", 60); p.add("msg assistant", 900); keepAtBottom(p); out.next = p.scrollTop;
console.log(JSON.stringify(out));
""")
    assert out["held"] == 0
    assert out["lifted"] == 760
    assert out["still"] == 960
    assert out["next"] == 1452  # the next question holds again
