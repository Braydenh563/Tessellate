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


#: A follow-on that leans on the last act: what is said, then the one step the last turn proposes and a value in it.
LEANS = [
    (["pin the groceries note", "and the wifi one too"], "pin_note", "wifi"),
    (["pin the groceries note", "yes please", "and the wifi one too"], "pin_note", "wifi"),
    (["pin the groceries note", "yes please", "same for the wifi note", "yes please", "and the rent one as well"], "pin_note", "rent"),
    (["tag my rent note housing", "yes please", "and the landlord note too"], "tag_note", "landlord"),
    (["delete the groceries note", "no don't", "delete it"], "delete_note", "groceries"),
    (["delete the groceries note", "no don't", "archive it instead"], "archive_note", "groceries"),
    (["create a category Bills", "yes please", "move the rent note there"], "edit_note", "bills"),
    (["make a mind map called Uni", "yes please", "add a node Exams to it"], "add_map_node", "exams"),
    (["note: my chemistry exam is on 29 December", "yes please", "remind me the day before"], "set_reminder", "2026-12-28"),
]


@pytest.mark.parametrize("said,step,holds", LEANS, ids=[" / ".join(s) for s, _, _ in LEANS])
def test_leans_on_the_last_act(chat, session, said, step, holds):
    from tessellate.core.database import Entry

    for line in said:
        last = chat.say(line)
    assert [s["name"] for s in last["steps"]] == [step], last["text"]
    arguments = last["steps"][0]["arguments"]
    note = " ".join(session.get(Entry, i).content for i in [arguments.get("note_id"), *arguments.get("note_ids", [])] if i)
    assert holds in f"{json.dumps(arguments)} {note}".lower()


def test_what_is_on_it_reads_the_note_just_changed(chat):
    chat.say("add a line to the groceries note: bread")
    chat.say("yes please")
    got = chat.say("what's on it now")
    assert "bread" in chat.seen(got) and "eggs" in chat.seen(got)
    assert "wifi" not in chat.seen(got)


def test_nothing_is_guessed_when_no_act_came_before(chat):
    """The same words after a question keep the reading they had."""
    chat.say("when is my dentist appointment?")
    assert not chat.say("and the wifi one too")["steps"]
    assert not chat.say("move the rent note there")["steps"]


def test_a_private_note_is_not_read_out_as_it(chat, session):
    from tessellate.core.database import Entry

    chat.say("add a line to the groceries note: bread")
    done = chat.say("yes please")
    assert done
    session.get(Entry, chat.history[-1]["frame"]["note_ids"][0]).is_private = True
    session.commit()
    assert "spinach" not in chat.seen(chat.say("what's on it now"))


#: The thing is made in the chat, then each act on it is said, turned down, said again and agreed.
CONVERSATIONS = {
    "map": ["make a mind map called Trips", "add the node Paris to the Trips mind map", "add the node Rome to the Trips mind map",
            "add the node Beach under Paris on the Trips mind map", "link Paris to Rome on the Trips mind map"],
    "document": ["write a document called Harbor report: The survey costs 400 euros.", "replace 400 euros with 450 euros in the Harbor report document",
                 "add Check the tide tables to the Harbor report document", "rename the document Harbor report to Harbor survey", "delete the document Harbor survey"],
    "goal": ["make a goal called Learn Spanish", "add grammar to the Learn Spanish goal", "tick grammar on the Learn Spanish goal", "make the Learn Spanish goal long term",
             "link the rent note to the Learn Spanish goal", "rename the goal Learn Spanish to Learn Italian", "finish the Learn Italian goal", "delete the Learn Italian goal"],
    "category": ["create a category Work", "move the rent note to Work", "rename the category Work to Job", "create a category Office", "merge category Office into Job", "delete the category Job"],
    "tag": ["tag the wifi note gym", "remove the tag gym from the wifi note", "tag the wifi note gym", "rename the tag gym to fitness", "delete the tag fitness"],
    "reminder": ["remind me to call Sam on Friday at 9am", "rename the reminder Call Sam to Ring Sam", "move the Ring Sam reminder to Monday at 10", "snooze the Ring Sam task until Friday", "mark the reminder Ring Sam done"],
    "board": ["start a board called Kitchen", "duplicate the Kitchen board", "rename the Kitchen board to Kitchen renovation"],
    "whiteboard": ["draw a rectangle that says Launch on the whiteboard", "change the Launch shape on the whiteboard to say Ship it", "move the Ship it shape on the whiteboard to the right",
                   "take the Ship it shape off the whiteboard", "put the Ship it shape back on the whiteboard"],
    "links": ["link the rent note to the landlord note", "unlink the rent note from the landlord note"],
    "contact": ["add a contact Genevieve 0412 000 111", "call Genevieve Gen", "log a call with Genevieve: asked about the lease", "stop calling Genevieve Gen"],
    "template": ["make a template called Lab report", "add a section called Discussion to the Lab report template", "delete the Lab report template"],
    "note": ["archive the wifi note", "unarchive the wifi note", "delete the wifi note", "restore the wifi note", "put the wifi note on the whiteboard"],
}


@pytest.mark.parametrize("name", CONVERSATIONS)
def test_a_thing_is_made_then_acted_on(chat, name):
    for ask in CONVERSATIONS[name]:
        first = chat.say(ask)
        assert first["steps"], f"{ask}: {first['text']}"
        assert chat.say("no thanks")["text"].startswith("Cancelled:")
        assert [s["name"] for s in chat.say(ask)["steps"]] == [s["name"] for s in first["steps"]]
        done = chat.say("yes please")
        assert any(e.get("type") == "act" and e.get("done") for e in done["events"]), f"{ask}: {done['text']}"


#: Acts whose own example (`act_registry`) needs nothing made first, said as the registry words them.
ALONE = """
reminder unpin append create_category edit_text set_theme board_shape check_learned archive new_note link counter
board_library make_diagram chat_sort meeting remember make_document chat_group contact_add make_template fact_edit pin rename set_name
make_board make_skill make_goal set_setting seed_examples
""".split()


@pytest.mark.parametrize("part", range(4))
def test_an_acts_own_example_is_a_conversation(chat, part):
    from tessellate.ai import act_registry

    for intent in ALONE[part::4]:
        ask = act_registry.ACTS[intent].example
        first = chat.say(ask)
        assert first["steps"], f"{ask}: {first['text']}"
        assert chat.say("no thanks")["text"].startswith("Cancelled:")
        assert [s["name"] for s in chat.say(ask)["steps"]] == [s["name"] for s in first["steps"]]
        done = chat.say("yes please")
        assert any(e.get("type") == "act" and e.get("done") for e in done["events"]), f"{ask}: {done['text']}"
