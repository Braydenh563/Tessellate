"""What waits on the device for the app keeps its words, its space and its chat (L-general-6552): a refused answer
goes to Capture's box, a shut private space's waits, a reload or a second tab makes no second chat."""

from __future__ import annotations

import shutil
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from tessellate.api import conversation_late
from tests._app_js import JS_DIR
from tests._js_run import run
from tests.test_held_chat_turn_1226 import TURN, _turn
from tests.test_private_words_in_the_browser_3722 import OUTBOX, _page

node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

#: The server refuses, or goes away after `state.until` sends.
SERVER = TURN + """
  const real = ctx.apiJson;
  ctx.apiJson = async (path, init) => {
    if (path.startsWith("/conversations")) {
      if (state.refuse) throw Object.assign(new Error("Too big"), { status: 413 });
      if (state.sent.length >= (state.until ?? 99)) throw new TypeError("Failed to fetch");
    }
    return real(path, init);
  };
  ctx.createNoteSafely.lock = { sync() {} };
"""


@node
def test_a_refused_answer_goes_into_captures_box_and_stays_private(tmp_path):
    out = _page(tmp_path, SERVER + """
  await hold("a", { id: 4 });
  state.gone = false; state.refuse = true;
  await ctx.flushNoteOutbox();
  say({ box: state.box.value, left: ctx.noteOutbox().length, private: ctx.prefs.get("captureDraftPrivate") ?? null });
""", *OUTBOX)
    assert out == {"box": "When?\n\nIn May a", "left": 0, "private": "true"}


@node
def test_a_refused_answer_with_no_box_to_go_to_is_kept(tmp_path):
    out = _page(tmp_path, SERVER + """
  await hold("a", { id: 4 });
  state.gone = false; state.refuse = true; state.box = null;
  await ctx.flushNoteOutbox();
  say(ctx.noteOutbox().length);
""", *OUTBOX)
    assert out == 1


@node
def test_what_is_held_goes_to_the_space_it_was_asked_in(tmp_path):
    out = _page(tmp_path, SERVER + """
  await ctx.createNoteSafely.turn({ question: "When?", answer: "In May", turn_key: "a" }, { conv: { id: 4 }, space: "asked", landed() {} });
  await ctx.noteOutboxAdd({ content: "a note" }, null, new TypeError("Failed to fetch"), "there");
  state.gone = false;
  await ctx.flushNoteOutbox();
  say(state.sent.map((call) => call[3]["X-Workspace-ID"]));
""", *OUTBOX)
    assert out == ["asked", "there"]


@node
def test_a_reload_between_two_held_answers_makes_no_second_chat(tmp_path):
    out = _page(tmp_path, SERVER + """
  const conv = { id: null };
  await hold("a", conv); await hold("b", conv);
  state.gone = false; state.until = 1;
  await ctx.flushNoteOutbox();
  const two = page(); await rest();
  await two.ctx.flushNoteOutbox();
  say([paths(), two.sent.map(([method, path]) => method + " " + path)]);
""", *OUTBOX)
    assert out == [["POST /conversations"], ["POST /conversations/9/turns"]]


@node
def test_an_answer_another_tab_sent_still_reaches_its_chat(tmp_path):
    out = _page(tmp_path, SERVER + """
  const conv = { id: null };
  await hold("a", conv);
  const two = page(); await rest();
  await two.ctx.flushNoteOutbox();
  state.gone = false;
  const before = ctx.apiJson, waited = [];
  ctx.apiJson = (path, init) => (waited.push(Number(init?.headers?.["X-Held-For"]) >= 0), before(path, init));
  await ctx.flushNoteOutbox();
  say([two.sent.length, conv.id, kept, paths(), waited]);
""", *OUTBOX)
    #: Sent again under its own `turn_key`, which the server saves once, and as a resend: a "Delete everything" since
    #: refuses it (it was let in, and the words came back).
    assert out == [1, 9, [["a", 9]], ["POST /conversations"], [True]]


@node
@pytest.mark.parametrize("status, held", [(423, True), (422, False)])
def test_an_answer_a_shut_space_refused_is_held(status, held):
    source = (JS_DIR / "chat-turn-after.js").read_text(encoding="utf-8")
    start = source.index("    async saveFailed(")
    method = source[start : source.index("\n    },\n", start) + 6]
    page = """
let asked = null;
const Kit = {}, copyToClipboard = () => {}, heldUntil = () => null, voiceLine = () => "", toast = () => {};
const api = { later: (error) => !error.status || error.status >= 500 };
const createNoteSafely = { turn: async (payload, more) => ((asked = more.space), { drop() {} }) };
const t = { convRef: { turns: [1] }, bubble: { dataset: {} }, checkpointed: false, answerRaw: "a", space: "shed" };
const stage = { %s };
""" % method.strip().rstrip(",")
    assert run("", page, "await stage.saveFailed(t, 1, {}, false, { status: %d }); return [Boolean(t.bubble.held), asked];" % status) == [held, "shed" if held else None]


def test_one_held_question_sent_by_two_tabs_at_once_is_one_chat(client, monkeypatch):
    real = conversation_late.earlier

    def slow(session, turn):
        found = real(session, turn)
        time.sleep(0.3)
        return found

    monkeypatch.setattr(conversation_late, "earlier", slow)
    with ThreadPoolExecutor(2) as pool:
        sent = list(pool.map(lambda _: client.post("/conversations", json=_turn("One?", "First.", "two", waited_ms=5)), range(2)))
    assert [r.status_code for r in sent] == [201, 201], [r.text for r in sent]
    assert len({r.json()["id"] for r in sent}) == 1
    assert len(client.get(f"/conversations/{sent[0].json()['id']}").json()["messages"]) == 2
