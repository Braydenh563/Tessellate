"""Edit this answer writes to the answer it was opened on, whatever was deleted since (chat hunt, 2026-12-22).

The number was fixed when the chat was opened, so after a message above was deleted the edit was saved over the next
answer. A second edit opened with the words from before the first one, and Copy, Save as a note, Read aloud and the
rest kept reading them.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

HARNESS = """
const calls = [];
class El {
  constructor() { this.children = []; this.dataset = {}; this.on = {}; this.classList = { add() {}, remove() {}, contains: () => false }; }
  setAttribute() {} append(...n) { this.children.push(...n); } after(n) { opened = n; } remove() {} focus() {} insertBefore() {}
  addEventListener(name, fn) { this.on[name] = fn; }
  querySelector() { return null; }
}
let opened = null;
const document = { createElement: () => new El() };
const answers = [0, 1, 2].map((i) => Object.assign(new El(), { answerText: "a" + i }));
answers[0].dataset.unsaved = "1";
const $ = () => ({ querySelectorAll: (sel) => answers.filter((n) => !(sel.includes(":not([data-unsaved])") && n.dataset.unsaved)) });
const chatConv = { id: 7, turns: [{ answer: "a1" }, { answer: "a2" }] };
const apiJson = async (url, opts) => { calls.push([url, JSON.parse(opts.body).content]); };
const toast = () => {}, editedMarker = () => new El(), openConversation = () => {};
const pushRequestUndo = (label, url, method, undo) => calls.push(["undo", url, undo.content]);
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_an_edit_lands_on_its_own_turn_and_the_next_edit_opens_on_the_new_words():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    kit = (JS_DIR / "gesture-kit.js").read_text(encoding="utf-8")
    fn = re.search(r"^  function editChatAnswer\(.*?^  \}", kit, re.S | re.M).group(0)
    script = (
        HARNESS
        + fn
        + """
const handles = { bubble: answers[2], timeline: { answerElement: () => new El(), replaceAnswer() {} } };
(async () => {
  editChatAnswer(handles);
  const first = opened.children[0];
  const was = first.value;
  first.value = "new words";
  await opened.children[1].children[0].on.click();
  editChatAnswer(handles);
  console.log(JSON.stringify({ was, calls, again: opened.children[0].value }));
})();
"""
    )
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert got["was"] == "a2" and got["again"] == "new words"
    assert got["calls"] == [["/conversations/7/turns/1/answer", "new words"], ["undo", "/conversations/7/turns/1/answer", "a2"]]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_an_edit_begun_on_an_earlier_version_is_of_the_latest_one():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    kit = (JS_DIR / "gesture-kit.js").read_text(encoding="utf-8")
    fn = re.search(r"^  function editChatAnswer\(.*?^  \}", kit, re.S | re.M).group(0)
    script = (
        HARNESS
        + fn
        + """
const assistantMessageActions = { pager: (bubble, versions) => { bubble.answerText = versions.at(-1).text; } };
const bubble = Object.assign(answers[2], { versions: [{ text: "first" }, { text: "second" }], answerText: "first" });
(async () => {
  editChatAnswer({ bubble, timeline: { answerElement: () => new El(), replaceAnswer() {} } });
  const box = opened.children[0], was = box.value;
  box.value = "mended";
  await opened.children[1].children[0].on.click();
  console.log(JSON.stringify([was, bubble.versions.map((v) => v.text)]));
})();
"""
    )
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert got == ["second", ["first", "mended"]]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_undo_of_an_edit_brings_back_a_private_answers_own_words_and_the_ai_is_still_not_told_them():
    """Runs the page's own code in node with stubs. The turn holds what the AI is told in a private answer's place, and
    Undo wrote that line over the saved answer (L-general-8440)."""
    kit = (JS_DIR / "gesture-kit.js").read_text(encoding="utf-8")
    fn = re.search(r"^  function editChatAnswer\(.*?^  \}", kit, re.S | re.M).group(0)
    script = (
        HARNESS
        + fn
        + """
const bubble = Object.assign(answers[2], { answerText: "the key is under the ivy", dataset: { private: "1" } });
chatConv.turns[1].answer = "stand-in";
(async () => {
  editChatAnswer({ bubble, timeline: { answerElement: () => new El(), replaceAnswer() {} } });
  opened.children[0].value = "the key is under the fern";
  await opened.children[1].children[0].on.click();
  console.log(JSON.stringify({ undo: calls.at(-1), told: chatConv.turns[1].answer }));
})();
"""
    )
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert got == {"undo": ["undo", "/conversations/7/turns/1/answer", "the key is under the ivy"], "told": "stand-in"}


def test_an_answer_just_given_can_be_edited_as_a_reopened_one_can():
    """Source text: the two callers of the one actions row; the live one gave no Edit until the chat was opened again."""
    calls = re.findall(r"assistantMessageActions\(\{ bubble, text: answerRaw.*", (JS_DIR / "chat-turn-after.js").read_text(encoding="utf-8"))
    assert len(calls) == 1 and "onEdit: () => editChatAnswer(t)" in calls[0]


def test_the_message_actions_read_the_answer_as_it_stands():
    """Source text: the actions row is built once, at the answer's end, and an edit or another version changes the words after that."""
    js = (JS_DIR / "chat-turn.js").read_text(encoding="utf-8")
    start = js.index("function assistantMessageActions({")
    body = js[start : js.index("\n  function renderRecordsDetails(", start)]
    row = body[body.index("chatMessageActions([") : body.index("//: A reopened turn (L165)")]
    assert "bubble.answerText = text;" in body
    used = [line.strip() for line in row.splitlines() if re.search(r"[(,\s]text\)", line)]
    assert not used, used
