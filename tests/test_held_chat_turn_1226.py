"""An answer that ended while the app was away is in the chat once the app is back, once and in its place
(L-general-6552; `node scripts/bad_days_browser.js answer_cut` is the live run).

Measured before: the server gone mid-answer, "Couldn't save this chat turn", and after it came back the chat held the
question alone.
"""

from __future__ import annotations

import shutil
from datetime import datetime, timedelta

import pytest

from tests._app_js import JS_DIR
from tests._js_run import function, run
from tests.test_private_words_in_the_browser_3722 import OUTBOX, _page


def _turn(question: str, answer: str, key: str, **more) -> dict:
    return {"question": question, "answer": answer, "turn_key": key, **more}


def _said(client, chat: int) -> list[str]:
    return [m["content"] for m in client.get(f"/conversations/{chat}").json()["messages"]]


def test_a_turn_sent_twice_is_saved_once(client):
    chat = client.post("/conversations", json=_turn("One?", "First.", "a")).json()["id"]
    for _ in range(2):
        sent = client.post(f"/conversations/{chat}/turns", json=_turn("Two?", "Second.", "b", waited_ms=5))
        assert sent.status_code == 200, sent.text
    assert _said(client, chat) == ["One?", "First.", "Two?", "Second."]


def test_a_new_chat_sent_again_is_the_same_chat(client):
    first = client.post("/conversations", json=_turn("One?", "", "a")).json()["id"]
    again = client.post("/conversations", json=_turn("One?", "All of it.", "a", waited_ms=9000)).json()["id"]
    assert again == first and _said(client, first) == ["One?", "All of it."]
    asked_anew = client.post("/conversations", json=_turn("One?", "All of it.", "z", waited_ms=9000)).json()["id"]
    assert asked_anew != first


def test_the_finished_turn_takes_the_place_of_its_own_half_and_no_other(client):
    """Another window asked something meanwhile: the last turn is not this one's."""
    chat = client.post("/conversations", json=_turn("One?", "Fir", "a")).json()["id"]
    client.post(f"/conversations/{chat}/turns", json=_turn("Two?", "From another window.", "b"))
    client.put(f"/conversations/{chat}/turns/last", json=_turn("One?", "First, whole.", "a"))
    assert _said(client, chat) == ["One?", "First, whole.", "Two?", "From another window."]


def test_another_try_at_an_answer_that_waited_replaces_only_its_own_question(client):
    chat = client.post("/conversations", json=_turn("One?", "First.", "a")).json()["id"]
    client.put(f"/conversations/{chat}/turns/last", json=_turn("One?", "Better.", "b", waited_ms=5))
    assert _said(client, chat) == ["One?", "Better."]
    client.post(f"/conversations/{chat}/turns", json=_turn("Two?", "Second.", "c"))
    client.put(f"/conversations/{chat}/turns/last", json=_turn("One?", "Best.", "d", waited_ms=5))
    #: In its own place, as `replace_last_turn` has it since another window's later turns are looked past, not only spared.
    assert _said(client, chat) == ["One?", "Best.", "Two?", "Second."], "the turn asked since is not written over"


def test_an_answer_that_waited_keeps_the_time_it_was_given(client):
    chat = client.post("/conversations", json=_turn("One?", "First.", "a", waited_ms=3_600_000)).json()["id"]
    client.post(f"/conversations/{chat}/turns", json=_turn("Two?", "Second.", "b"))
    messages = client.get(f"/conversations/{chat}").json()["messages"]
    waited, now = (datetime.fromisoformat(messages[i]["at"]) for i in (1, 3))
    assert timedelta(minutes=60) <= now - waited < timedelta(minutes=61)


def test_an_answer_that_quotes_a_private_note_is_found_again_under_its_seal(client):
    """The hub's seal (`private_answers.py`) puts the reply away; the turn sent again still knows its own row."""
    client.headers["X-Auth-Token"] = client.post("/auth/setup", json={"password": "testpassword123"}).json()["token"]
    words = "the osprey nest is behind the old mill by the river"
    note = client.post("/entries", json={"content": words}).json()["id"]
    hidden = client.post(f"/entries/{note}/privacy", json={"private": True})
    assert hidden.status_code == 200
    chat = client.post("/conversations", json=_turn("Where?", "You wrote: " + words, "a")).json()["id"]
    client.post(f"/conversations/{chat}/turns", json=_turn("Where?", "You wrote: " + words + ". Done.", "a", waited_ms=5))
    messages = client.get(f"/conversations/{chat}").json()["messages"]
    assert len(messages) == 2
    assert messages[1]["content"].endswith("Done.")


node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

TURN = """
  const state = page(), { ctx } = state; await rest();
  state.gone = true;
  const kept = [];
  const hold = (key, conv, more = {}) => ctx.createNoteSafely.turn({ question: "When?", answer: "In May " + key, turn_key: key }, { conv, ...more, landed: (saved) => kept.push([key, saved.id]) });
  const paths = () => state.sent.map(([method, path]) => method + " " + path);
"""


@node
def test_held_answers_go_out_in_order_into_the_chat_they_belong_to(tmp_path):
    out = _page(tmp_path, TURN + """
  const conv = { id: null }, old = { id: 4 };
  await hold("a", conv); await hold("b", conv); await hold("c", old, { replaces: true });
  const waiting = ctx.noteOutbox().length === 3 && !atRest().includes("In May");
  await ctx.flushNoteOutbox();
  const still = state.sent.length;
  state.gone = false;
  await ctx.flushNoteOutbox();
  say(({ waiting, still, paths: paths(), kept, left: ctx.noteOutbox().length }));
""", *OUTBOX)
    assert out == {
        "waiting": True, "still": 0, "left": 0,
        "paths": ["POST /conversations", "POST /conversations/9/turns", "PUT /conversations/4/turns/last"],
        "kept": [["a", 9], ["b", 9], ["c", 9]],
    }  # fmt: skip


@node
def test_every_answer_waits_sealed_and_a_dropped_one_is_never_sent(tmp_path):
    out = _page(tmp_path, TURN + """
  const held = await hold("a", { id: 3 });
  const sealed = !atRest().includes("In May");
  held.drop();
  state.gone = false;
  await ctx.flushNoteOutbox();
  say(({ sealed, sent: state.sent.length }));
""", *OUTBOX)
    assert out == {"sealed": True, "sent": 0}


@node
def test_no_room_to_keep_it_is_said_and_not_taken_for_kept(tmp_path):
    out = _page(tmp_path, TURN + """
  state.noRoom = true;
  say((await hold("a", { id: 3 })));
""", *OUTBOX)
    assert out is None


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize("typed, box", [("", "One?\nTwo?"), ("half a", "half a\nOne?\nTwo?"), ("Two? and", "Two? and\nOne?")])
def test_a_question_the_app_never_got_goes_into_the_box_the_lock_seals(typed, box):
    """Asked while the app was gone, it was on the page alone, and the restart's lock loads the page afresh
    (`node scripts/bad_days_browser.js asked_while_gone` is the live run)."""
    source = (JS_DIR / "chat-turn-after.js").read_text(encoding="utf-8")
    listener = function("chat-turn-after.js", "takeAsked") + '\n  document.addEventListener("typed-words-keep", takeAsked);'
    assert listener.splitlines()[-1] in source
    page = """
let keep; class Event {} const input = { value: %r, dispatchEvent() {} };
const $ = () => input;
const document = { addEventListener: (name, fn) => { keep = fn; }, querySelectorAll: () => [{ asked: "One?" }, {}, { asked: "Two?" }] };
""" % typed
    assert run(listener, page, "keep(); return input.value;") == box
