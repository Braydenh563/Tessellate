"""L-chat-3240: a page reloaded while an answer is being written keeps the words it had.

The browser cuts the stream as the page goes, and the save that error made was cut off with it: the question came back
with no answer, and one asked in an existing chat did not come back at all."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

AFTER = (JS_DIR / "chat-turn-after.js").read_text(encoding="utf-8")


def _method(name: str) -> str:
    return re.search(rf"^    ((?:async )?{name}\(.*?^    \}}),", AFTER, re.S | re.M).group(1)


def _node(script: str):
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr[-600:]
    return json.loads(done.stdout)


PAGE = """
const on = {}, wrote = [], none = [], timers = [];
globalThis.addEventListener = (type, run) => (on[type] = run);
globalThis.setTimeout = (run) => timers.push(run);
const document = { addEventListener() {} }, savedPersona = () => null;
const chatQueue = { items: ["next"], live: new Map(), held: false };
const apiJson = async (path, opts) => { wrote.push([opts.method, path, opts.keepalive ?? false, JSON.parse(opts.body)]); return { id: 9, title: "t" }; };
const Kit = { chatSendTurn: { stage: {} } }, streamChatEvents = { heldBody: () => ({}) };
const turn = (more) => ({ question: "q", opts: {}, effectiveUseTools: false, toolEvents: none, sentImages: none, sentDocuments: none, sentFiles: none, sentMediaFiles: none,
  sentAttachments: none, sentBoards: none, timeline: { text: () => "so far", thinkingText: () => "", serialise: () => [] }, convRef: { id: 4, turns: [] }, bubble: {}, viewing: () => false, ...more });
"""


def _script(body: str) -> str:
    keep = AFTER[AFTER.index("  const savedElsewhere = ") : AFTER.index("  // The stages after the stream: failure,")]
    stage = ", ".join(_method(name) for name in ("fail", "persist", "checkpointTurn", "writeCheckpoint"))
    return f"(async () => {{ {PAGE} Object.assign(Kit.chatSendTurn.stage, {{ {stage} }});\n{keep}\n{body} }})();"


def test_leaving_saves_the_words_so_far_as_a_stopped_answer_once():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    got = _node(_script("""const t = turn(); chatQueue.live.set(t.convRef, { turn: t });
on.beforeunload(); on.pagehide();
Kit.chatSendTurn.stage.fail(t, new TypeError("network error"));
await t.checkpointRun;
Kit.assistantMessageActions = () => {}; Kit.chatSendTurn.stage.record = () => ({});
await Kit.chatSendTurn.stage.persist(t);
console.log(JSON.stringify({ wrote, stopped: t.stopped, failure: t.failure ?? null, held: chatQueue.held }));"""))
    assert len(got["wrote"]) == 1, "saved twice, or not at all"
    method, path, keepalive, body = got["wrote"][0]
    assert (method, path, keepalive) == ("POST", "/conversations/4/turns", True)
    assert body["answer"] == "so far" and body["stopped"] is True and body["resume"]["cutWords"] is True
    assert got["stopped"] is True and got["failure"] is None and got["held"] is True


def test_staying_after_the_question_ends_the_leaving():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    got = _node(_script("""on.beforeunload(); const asked = chatQueue.leaving; timers.forEach((run) => run());
console.log(JSON.stringify([asked, chatQueue.leaving]));"""))
    assert got == [True, False]


def test_a_private_chat_is_never_written():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    got = _node(_script("""const t = turn({ convRef: { id: null, private: true } }); chatQueue.live.set(t.convRef, { turn: t });
on.beforeunload(); console.log(JSON.stringify(wrote));"""))
    assert got == []


def test_a_new_chat_is_named_once_answered_and_never_over_a_name_given_meanwhile():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    due = re.search(r"^  function newChatNeedsName\(.*?^  \}", AFTER, re.S | re.M).group(0)
    got = _node(f"""{due}
const made = (more) => ({{ madeTitle: "a", answerRaw: "words", ...more }}), t = made(), first = {{ title: "a" }};
console.log(JSON.stringify([newChatNeedsName(t, first), newChatNeedsName(t, first), newChatNeedsName(made(), {{ title: "renamed by hand" }}),
  newChatNeedsName(made({{ answerRaw: "" }}), first), newChatNeedsName({{ answerRaw: "w" }}, first)]));""")
    assert got == [True, False, False, False, False]
    assert "if (saved && newChatNeedsName(t, saved)) nameChat(convRef.id);" in _method("saved")
    assert "t.madeTitle = created.title" in _method("writeCheckpoint")
