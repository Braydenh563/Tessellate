"""Continue on a stopped answer asks the question that was asked, with the words so far, and the one answer grows
(audit 2026-12-22 a1 harness, fake transport). It went out as a question of its own, "Continue from where you
stopped...", so the notes were searched for its words and a second answer began under a canned bubble."""

from __future__ import annotations

import json
import re

import pytest

from tessellate.api import chat_carry
from tessellate.entry import manager
from tests._app_js import frontend_text

QUESTION = "tell me about the garden beans netting"


def _turn(client, **more):
    with client.stream("POST", "/chat/stream", json={"question": QUESTION, "use_tools": False, **more}) as r:
        assert r.status_code == 200
        events = [json.loads(line) for line in r.iter_lines() if line.strip()]
    said = "".join(e.get("delta", "") for e in events if e["type"] == "answer")
    finals = [e["text"] for e in events if e["type"] == "answer_final"]
    return events, finals[-1] if finals else said


@pytest.fixture
def asked(session, fake_ollama, monkeypatch):
    manager.create_entry(session, "# Garden\n\nThe garden beans need netting next week, before the pigeons come.")
    session.commit()
    seen = []

    def chat_stream(model, messages, *args, **kwargs):
        seen.append(messages)
        yield {"content_delta": fake_ollama.librarian_reply[:5]}
        yield {"content_delta": fake_ollama.librarian_reply[5:]}

    monkeypatch.setattr(fake_ollama, "chat_stream", chat_stream)
    return seen


def test_the_rest_is_added_to_the_words_so_far(ai_client, fake_ollama, asked):
    fake_ollama.librarian_reply = "netting next week, before the pigeons come."
    events, said = _turn(ai_client, continue_from="The garden beans need nett")
    assert said == "The garden beans need netting next week, before the pigeons come."
    sent = asked[-1]
    assert sent[-2] == {"role": "assistant", "content": "The garden beans need"}
    assert sent[-1]["content"] == chat_carry.CARRY_ON
    assert QUESTION in sent[-3]["content"], "the question that was asked is the one the notes were read for"
    assert "pigeons" in sent[-3]["content"], "with its notes"
    assert not [e for e in events if e["type"] == "composed_preview"], "the stopped answer is what is on screen"


def test_a_model_that_starts_over_is_heard_once(ai_client, fake_ollama, asked):
    whole = "The garden beans need netting next week, before the pigeons come."
    fake_ollama.librarian_reply = whole
    assert _turn(ai_client, continue_from="The garden beans need netting next we")[1] == whole


def test_a_full_sentence_is_kept_whole(ai_client, fake_ollama, asked):
    fake_ollama.librarian_reply = "The pigeons come before then."
    said = _turn(ai_client, continue_from="The garden beans need netting next week.")[1]
    assert said == "The garden beans need netting next week. The pigeons come before then."


def test_an_agent_answer_is_continued_the_same_way(ai_client, fake_ollama, asked):
    """Agent is the default mode, and most of its answers use no tool: its stopped words grow too."""
    fake_ollama.librarian_reply = "netting next week."
    assert _turn(ai_client, continue_from="The garden beans need nett", use_tools=True)[1] == "The garden beans need netting next week."


def test_a_first_ask_is_sent_as_it_was(ai_client, fake_ollama, asked):
    fake_ollama.librarian_reply = "The garden beans need netting next week."
    _turn(ai_client)
    assert asked[-1][-1]["role"] == "user" and QUESTION in asked[-1][-1]["content"]


def test_the_page_sends_the_words_and_no_bubble_of_its_own():
    """Source text: the button is drawn by page JS; the browser run is in the commit's numbers."""
    turn = frontend_text("chat-turn.js")
    at = turn.index("stopped && (spec.skill || spec.hasTools || spec.cutWords)")
    assert "regenerateFromBubble(bubble, { continueFrom: bubble.answerText })" in turn[at : at + 1400]
    edit = frontend_text("chat-edit.js")
    call = re.search(r"if \(continueFrom\) return sendChatMessage\(.*", edit).group(0)
    #: 6f58e6c53b: a turn that was never saved has no last row to replace, so `replaceLast` follows `unsaved`.
    assert "skipUserBubble: true, replaceLast: !unsaved, " in call and "restore: bubble, continueFrom" in call
    assert "body.continue_from = continueFrom" in frontend_text("answer-kit.js")
