"""Source text: most of this is browser script and CSS that pytest cannot run; node runs what it can.

A long answer is read from its start (audit b1, 2026-12-22).

Source text run in node against stubs, not in a browser (measured there: at 1440 the 1,181px answer's
top was at -560px when it finished, at 390 at -1,320px): the pane follows the end only until the asked
question reaches its top, then holds still.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._app_js import with_pieces

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _follow_code() -> str:
    source = with_pieces("chat-agent.js")
    start = source.index("const SCROLL_STICK_SLACK")
    follow = source[start : source.index('//: **The "still writing" pill', start)]
    #: The hold itself arrives with the turn's own files (chat-turn-stream.js).
    stream = with_pieces("chat-turn-stream.js")
    return follow + stream[stream.index("//: **A long answer is read from its start**") :]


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
    return _node(STUBS + _follow_code() + body)


def _node(script: str):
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
keepAtBottom.lift(p); keepAtBottom(p); out.lifted = p.scrollTop;
reply.height = 1400; keepAtBottom(p); out.still = p.scrollTop;
p.add("msg user", 60); p.add("msg assistant", 900); keepAtBottom(p); out.next = p.scrollTop;
console.log(JSON.stringify(out));
""")
    assert out["held"] == 0
    assert out["lifted"] == 760
    assert out["still"] == 960
    assert out["next"] == 1452  # the next question holds again


def test_a_phone_chip_says_its_count_instead_of_cutting_its_words():
    """Measured at 390: the Sources chip showed 150 of its 172px ("Source…") and Evidence 43 of 53
    ("E…"; its count moved to the list of sources, L-chat-8500). The chip carries a short form that the phone rules show in place of the long one."""
    kit = with_pieces("answer-foot.js")
    start = kit.index("function footShortLabel")
    code = kit[start : kit.index("let answerFootCount", start)]
    out = _node(
        code
        + """
console.log(JSON.stringify([
  footShortLabel("ph:books Sources: 6 notes · 1 document · 1 mind map"),
  footShortLabel("ph:books Also read: 2 reminders"),
  footShortLabel("ph:list-checks How it was made"),
]));
"""
    )
    assert out == ["Sources 8", "Also read 2", ""]
    css = (ROOT / "frontend" / "css" / "answer-foot-lazy.css").read_text(encoding="utf-8")
    phone = css[css.index("On a phone the foot is one line") :]
    assert ".answer-foot-chip > .answer-foot-short {\n    display: inline;" in phone
    assert ".answer-foot-bar > .answer-foot-chip[data-short] > .ph-text {\n    display: none;" in phone


def test_a_citation_mark_never_lands_inside_a_number():
    """"go back to 75[1]%." (audit a1): the mark sat at the last letter or digit, before the unit."""
    kit = with_pieces("answer-cite.js")
    start = kit.index("function citationInsertionPoint")
    code = kit[start : kit.index("function addInlineCitations", start)]
    out = _node(
        code
        + r"""
const CITATION_CLOSING = /[.!?:;,)\]"'”’…。！？）」』】〕]/, CITATION_INLINE_TAGS = new Set(), Node = { TEXT_NODE: 3 };
const at = (data, word) => {
  let head = data;
  const node = { data, nextSibling: null, parentNode: null, splitText(end) { head = data.slice(0, end); return { parentNode: null }; } };
  citationInsertionPoint(node, data.indexOf(word) + word.length - 1, []);
  return head;
};
console.log(JSON.stringify([
  at("go back to 75%. Then", "75"),
  at("it costs 3,500 now", "3"),
  at("bake at 230°C, then", "230"),
  at("on floor 3. 5 people came", "3"),
  at("the word only here", "word"),
]));
"""
    )
    assert out == ["go back to 75%.", "it costs 3,500", "bake at 230°C,", "on floor 3.", "the word"]


def test_compress_is_gated_like_the_other_model_controls():
    """With no model the row greys and offers one, instead of a 503 toast (audit a1)."""
    chat = (ROOT / "frontend/js/chat.js").read_text()
    row = chat[chat.index("Compress the earlier messages") :]
    row = row[: row.index("run:")]
    assert 'needsModel: "Compressing needs a model"' in row
    assert "modelOffer:" in row
    rows = (ROOT / "frontend/js/sheets-selects.js").read_text()
    assert "Object.assign(button.dataset, item.data)" in rows
    css = (ROOT / "frontend/css/05-sidebars-themes.css").read_text()
    assert ".action-menu .menu-item.ai-unavailable {" in css


def test_switching_ask_or_agent_raises_no_settings_toast():
    """The pressed button already shows the mode; the toast sat on it (audit a1)."""
    for name, mark in (("status-bar.js", "async function setChatMode"), ("wiring.js", '$("tools-toggle").addEventListener("change"')):
        body = (ROOT / "frontend/js" / name).read_text()
        body = body[body.index(mark) :]
        body = body[: body.index(".catch(")]
        assert "noToast: true" in body, name
    saved = (ROOT / "frontend/js/settings-data.js").read_text()
    assert "if (quiet || noToast) return;" in saved  # still in Recent changes and Ctrl+Z


def test_the_activity_panel_is_wide_enough_for_its_three_tabs():
    """444px of tabs stood in a 356px strip, History cut off (audit c1).

    30rem fixed it first; since the count stands under its word (e5a9a6b0e0) three equal tabs fit
    26rem: 388px of strip, 388px of tabs at 1440, 310 and 310 at 390 (measured 2026-12-22)."""
    css = (ROOT / "frontend/css/07-whiteboard-misc.css").read_text()
    rule = css[css.index("\n.agent-monitor {") :]
    assert "width: min(26rem, calc(100vw - var(--space-8) * 2));" in rule[: rule.index("}")]
    lazy = (ROOT / "frontend/css/popup-anatomy-lazy.css").read_text()
    assert ".activity-tabs .pop-tab-glyph" in lazy


def test_an_off_screen_head_costs_no_style_recalculation():
    """Forty `<use>` heads doubled the style pass on coming back to a long chat (audit b3)."""
    css = (ROOT / "frontend/css/03-dashboard-widgets.css").read_text()
    rule = css[css.index("\n.msg-avatar {") :]
    rule = rule[: rule.index("\n}")]
    assert "content-visibility: auto;" in rule
    assert "contain-intrinsic-size: auto 1.25rem;" in rule


def test_the_hold_starts_at_the_attached_cards_above_the_question():
    """The cards sit above the bubble, so holding at the bubble hid what was sent with it (blind test 1222)."""
    out = _run("""
const p = pane(500), out = {};
p.add("msg assistant", 600);
const cards = p.add("msg-attachments", 70);
const asked = p.add("msg user", 60);
asked.cards = cards;
p.add("msg assistant", 1200);
keepAtBottom(p); out.top = p.scrollTop;
console.log(JSON.stringify(out));
""")
    assert out["top"] == 592
