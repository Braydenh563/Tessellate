"""L-chat-1907: scripted multi-turn conversations for the acts, the in-app features and vague asks, model off and on.

The page's history is mimicked: the last turn carries `pending_act` and `pending_id` while its card waits.
With the model on the fake's reply stands for the answer, so a question turn checks that the wanted note
reached the model's prompt; act and card turns must read the same as with no model.
"""

from __future__ import annotations

import json

import pytest

from tests import _ask_set
from tests._clock import pin_clock


class Chat:
    def __init__(self, client):
        self.client, self.history, self.model = client, [], None

    def seen(self, got: dict) -> str:
        """The answer, or what the model was given to write it from, this turn."""
        calls = [*self.model.chat_calls[got["calls"][0] :], *self.model.tool_rounds[got["calls"][1] :]] if self.model else []
        return (json.dumps(calls, ensure_ascii=False) if calls else got["text"]).lower()

    def say(self, question: str) -> dict:
        calls = (len(self.model.chat_calls), len(self.model.tool_rounds)) if self.model else (0, 0)
        with self.client.stream("POST", "/chat/stream", json={"question": question, "history": self.history[-4:]}) as response:
            events = [json.loads(line) for line in response.iter_lines() if line.strip()]
        text = "".join(e.get("delta", "") for e in events if e.get("type") == "answer")
        frame = next((e["frame"] for e in events if e.get("type") == "frame"), None)
        cards = [e for e in events if e.get("type") == "act" and e.get("consent_id") and e.get("steps") and not e.get("done")]
        for turn in self.history:
            turn.pop("pending_act", None), turn.pop("pending_id", None)
        turn = {"question": question, "answer": text, **({"frame": frame} if frame else {})}
        if cards:
            turn |= {"pending_act": cards[-1]["label"], "pending_id": cards[-1]["consent_id"]}
        self.history.append(turn)
        return {"text": text, "events": events, "calls": calls, "steps": [s for c in cards for s in c["steps"]]}


@pytest.fixture(params=["off", "on"])
def chat(request, session, monkeypatch):
    from tessellate.entry import manager

    client = request.getfixturevalue("client" if request.param == "off" else "ai_client")
    pin_clock(monkeypatch, _ask_set.NOW)
    for note in _ask_set.NOTES:
        manager.create_entry(session, note)
    session.commit()
    talk = Chat(client)
    talk.model = request.param == "on" and request.getfixturevalue("fake_ollama")
    return talk


#: One conversation per act: ask it, turn it down, ask again, agree. The step is what the card proposes.
ACTS = [
    ("remind me to call mum on friday at 5pm", "set_reminder"),
    ("tag my rent note housing", "tag_note"),
    ("delete the groceries note", "delete_note"),
    ("pin the wifi note", "pin_note"),
    ("archive the groceries note", "archive_note"),
    ("add a line to the groceries note: bread", "edit_note"),
    ("rename the wifi note to Home network", "edit_note"),
    ("move the rent note to Bills", "edit_note"),
    ("create a category Bills", "create_category"),
    ("note: the bins go out on Monday", "create_note"),
    ("switch to dark mode", "set_theme"),
    ("make a mind map called Uni", "create_mindmap"),
    ("start a board called Uni", "create_mindmap"),
    ("call me Jo", "set_display_name"),
    ("start a meeting", "start_meeting"),
    ("link the rent note to the landlord note", "link_notes"),
    ("add a contact Sam 0412 000 111", "edit_contacts"),
]


@pytest.mark.parametrize("ask,step", ACTS, ids=[a for a, _ in ACTS])
def test_act_conversation(chat, ask, step):
    first = chat.say(ask)
    assert [s["name"] for s in first["steps"]] == [step], first["text"]
    assert chat.say("no thanks")["text"].startswith("Cancelled:")
    again = chat.say(ask)
    assert [s["name"] for s in again["steps"]] == [step], again["text"]
    done = chat.say("yes please")
    assert any(e.get("type") == "act" and e.get("done") for e in done["events"]), done["text"]


#: A waiting reminder card, then a change of time said as people say it (L-chat-1907).
AMENDS = [
    ("make it saturday", "2026-12-26T17:00:00", "saturday"),
    ("actually 6pm", "2026-12-25T18:00:00", "6pm"),
    ("no, make it sunday at 9am", "2026-12-20T09:00:00", "sunday"),
    ("change it to 7pm instead", "2026-12-25T19:00:00", "7pm"),
    ("make it the 23rd", "2026-12-23T17:00:00", "23rd"),
    ("make it 23rd", "2026-12-23T17:00:00", "23rd"),
]


@pytest.mark.parametrize("said,due,_word", AMENDS, ids=[a for a, *_ in AMENDS])
def test_waiting_reminder_is_amended(chat, said, due, _word):
    chat.say("remind me to call mum on friday at 5pm")
    old = chat.history[-1]["pending_id"]
    turn = chat.say(said)
    assert [s["name"] for s in turn["steps"]] == ["set_reminder"], turn["text"]
    assert turn["steps"][0]["arguments"] == {"text": "Call mum", "due_at": due}
    assert any(e.get("cancel") and e.get("consent_id") == old for e in turn["events"])
    assert any(e.get("done") for e in chat.say("yes")["events"])


#: How-to asks name a feature, not a count of the person's own things.
HOWTO = [
    ("how do I make a mind map", "Boards & maps"),
    ("how do I use the whiteboard", "Boards & maps"),
    ("how do I make a reminder", "Reminders"),
    ("how do I change the theme", "Appearance"),
    ("how do I export my notes", "Export"),
    ("how do I back up", "export"),
    ("how do I search", "Ctrl+P"),
    ("how do I tag a note", "#word"),
    ("how do I pin a note", "favourite"),
    ("how do I delete a note", "bin"),
    ("how do I add a document", "document"),
]


@pytest.mark.parametrize("ask,span", HOWTO, ids=[a for a, _ in HOWTO])
def test_feature_howto(chat, ask, span):
    chat.say("when is my mid sem")
    got = chat.say(ask)
    assert span.lower() in chat.seen(got), got["text"][:200]


#: Vague and elliptical asks; a span is wanted in the answer (model off) or in the model's prompt (on).
VAGUE = [
    [("rent?", "320"), ("and when", "30 June")],
    [("stuff about japan", "Tokyo"), ("more", None)],
    [("hmm the thing about the car", "car"), ("how much was it", None)],
    [("anything on milo", "Milo"), ("what about the vaccination", "20 February")],
]


@pytest.mark.parametrize("turns", VAGUE, ids=[t[0][0] for t in VAGUE])
def test_vague_conversation(chat, turns):
    for ask, span in turns:
        got = chat.say(ask)
        assert got["text"].strip(), ask
        if span is None:
            continue
        assert span.lower() in chat.seen(got), f"{ask!r} -> {got['text'][:200]!r}"
