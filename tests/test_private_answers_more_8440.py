"""Held answers through Undo, two devices, copies, automatic names, one-word names and a lock mid-answer
(L-general-8440): each was a way to lose a held answer or to leave one readable."""

# The fixtures are the other files' own, taken by name.
# ruff: noqa: F401, F811

import json

import pytest
from sqlalchemy import select

from tessellate.ai import agent_events
from tessellate.core import spacelock, vault
from tessellate.core.database import Conversation
from tessellate.entry import private_answers
from tests.test_private_answers_writes_8440 import (
    ANSWER,
    PASSWORD,
    WORDS,
    _lock,
    _messages,
    _move,
    _regenerate,
    _turn,
    _unlock,
    moved,
    signed_in,
    space,
)
from tests.test_sync_carries_1222 import keyed, set_private
from tests.test_sync_media_1223 import change, every
from tests.test_sync_people_1223 import chat as sync_chat
from tests.test_sync_segments import pair

# Undo of a delete -----------------------------------------------------------------------------------------------------


def test_a_chat_whose_held_title_names_many_notes_can_be_undeleted(client, space):
    notes = [client.post("/entries", json={"content": f"private fact {i} about the quokka burrow location"}).json()["id"] for i in range(200)]
    body = {**_turn("tell me", "The burrow facts."), "raw_results": [{"id": i} for i in notes]}
    chat = client.post("/conversations", json=body).json()["id"]
    named = client.put(f"/conversations/{chat}", json={"title": "Quokka burrow locations"})
    assert named.status_code < 300, named.text
    done = client.post(f"/spaces/{space}/move-notes", json={"ids": notes})
    assert done.status_code == 200, done.text
    _lock(client)
    gone = client.delete(f"/conversations/{chat}").json()["restore"]
    assert len(gone["sealed_title"]) > 2000, "the case this is about"
    back = client.post("/conversations/restore", json=gone)
    assert back.status_code == 201, back.text


def test_a_titles_refs_are_what_the_title_itself_quotes(client, session, space):
    notes = [client.post("/entries", json={"content": text}).json()["id"] for text in (WORDS, "The bread proves in the airing cupboard upstairs.")]
    body = {**_turn("tell me", f"{ANSWER} The bread proves in the airing cupboard upstairs."), "raw_results": [{"id": i} for i in notes]}
    chat = client.post("/conversations", json=body).json()["id"]
    named = client.put(f"/conversations/{chat}", json={"title": "Quokkatown gate"})
    assert named.status_code < 300, named.text
    done = client.post(f"/spaces/{space}/move-notes", json={"ids": notes})
    assert done.status_code == 200, done.text
    session.expire_all()
    with vault.acting_for(client.headers["X-Auth-Token"]):
        refs, _was = private_answers._open(vault.key(), session.get(Conversation, chat).sealed_title)
    assert refs == {("note", notes[0])}


# Copies and automatic names -------------------------------------------------------------------------------------------


@pytest.fixture
def named(client, moved):
    """A held chat with a title of its own that quotes."""
    note, chat = moved
    done = client.put(f"/conversations/{chat}", json={"title": "Blue gate at Quokkatown station key"})
    assert done.status_code == 200, done.text
    return note, chat


def _title(client, chat):
    return client.get(f"/conversations/{chat}").json()["title"]


@pytest.mark.parametrize("shut", [True, False])
def test_a_fork_keeps_its_held_title_through_another_turn(client, named, shut):
    _note, chat = named
    if shut:
        _lock(client)
    fork = client.post(f"/conversations/{chat}/fork", json={}).json()["id"]
    done = client.post(f"/conversations/{fork}/turns", json=_turn("and bread", "A long proof."))
    assert done.status_code == 200, done.text
    _lock(client)
    assert _title(client, fork) == private_answers.TITLE_HELD
    _unlock(client)
    assert _title(client, fork).startswith("Blue gate at Quokkatown station key")


def test_an_automatic_name_never_replaces_a_held_one(client, named):
    _note, chat = named
    _lock(client)
    done = client.post(f"/conversations/{chat}/retitle")
    assert done.status_code == 200, done.text
    _unlock(client)
    assert _title(client, chat) == "Blue gate at Quokkatown station key"


# A lock while answering -----------------------------------------------------------------------------------------------


def test_an_answer_asked_again_while_shut_is_saved_beside_the_held_one(client, moved):
    _note, chat = moved
    _lock(client)
    done = _regenerate(client, chat, "I could not find that.")
    assert done.status_code == 200, done.text
    assert [m["content"] for m in _messages(client, chat)[1::2]] == [private_answers.HELD, "I could not find that."]
    _unlock(client)
    assert _messages(client, chat)[1]["content"] == ANSWER


# One-word names -------------------------------------------------------------------------------------------------------

NAMED = [
    "Your list:\n- Chemotherapy\n- Bread",
    "1. Chemotherapy (due Friday)",
    "- [ ] Chemotherapy: not done",
    "You have **Chemotherapy** open.",
    "The goal “Chemotherapy” is open.",
    'The goal "Chemotherapy" is open.',
    "See [Chemotherapy](https://example.org).",
]
TALK = ["Chemotherapy is often given in cycles.", "- Ask the doctor what chemotherapy involves", "**Chemotherapy and radiotherapy** differ."]


def _said_then_shut(client, space, said):
    goal = client.post("/goals", json={"title": "Chemotherapy", "items": []}).json()["id"]
    chat = client.post("/conversations", json=_turn("goals?", said)).json()["id"]
    _move(client, space, "goal", goal)
    _lock(client)
    return _messages(client, chat)[1]["content"]


@pytest.mark.parametrize("said", NAMED)
def test_a_one_word_name_named_as_an_item_is_held(client, space, said):
    assert _said_then_shut(client, space, said) == private_answers.HELD


@pytest.mark.parametrize("said", TALK)
def test_a_one_word_name_in_ordinary_talk_is_not(client, space, said):
    assert _said_then_shut(client, space, said) == said


# What a tool read -----------------------------------------------------------------------------------------------------

READS = [
    ("list_goals", {"goals": [{"id": 3, "kind": "list"}]}, ("goal", 3)),
    ("edit_goals", {"id": 3}, ("goal", 3)),
    ("list_reminders", {"reminders": [{"id": 4}]}, ("reminder", 4)),
    ("set_reminder", {"id": 4}, ("reminder", 4)),
    ("complete_reminder", {"id": 4}, ("reminder", 4)),
    ("list_events", {"events": [{"id": 4}]}, ("reminder", 4)),
    ("add_event", {"id": 4}, ("reminder", 4)),
    ("get_person_page", {"open_reminders": [{"id": 4}]}, ("reminder", 4)),
    ("list_everything", {"items": [{"kind": "contact", "id": 5}]}, ("contact", 5)),
    ("edit_contacts", {"id": 5}, ("contact", 5)),
]


@pytest.mark.parametrize(("tool", "result", "ref"), READS)
def test_a_tool_says_which_goals_reminders_and_contacts_it_read(tool, result, ref):
    assert agent_events._tool_event(tool, {}, result)["read"] == [{"kind": ref[0], "id": ref[1]}]


def test_an_answer_whose_tool_read_a_goal_is_held_with_it(client, space):
    goal = client.post("/goals", json={"title": "Chemotherapy", "items": []}).json()["id"]
    event = agent_events._tool_event("list_goals", {}, {"goals": [{"id": goal, "title": "Chemotherapy"}]})
    body = {**_turn("goals?", "Your one goal is about the treatment."), "tools": [{**event, "result_summary": ""}]}
    chat = client.post("/conversations", json=body).json()["id"]
    _move(client, space, "goal", goal)
    _lock(client)
    assert _messages(client, chat)[1]["content"] == private_answers.HELD


# Two devices ----------------------------------------------------------------------------------------------------------

QUOTING = "It hangs behind the blue gate at Quokkatown station"


def _paired(keyed):
    a, b, sync, keys = keyed
    keys.at(a)
    note = a.write("The spare key hangs behind the blue gate at Quokkatown station", 1)
    row = sync_chat(a, "where", QUOTING, title="Blue gate at Quokkatown station", minute=2, raw_results=[{"id": note.id}])
    sync(b)
    keys.at(a)
    set_private(a.session, note, True)
    a.session.commit()
    change(a, row, 6, pinned=True)
    return a, b, sync, keys


def _reads(book, keys):
    """Each chat here as this device's own key opens it: (title, answer)."""
    keys.at(book)
    rows = every(book, Conversation)
    return [(private_answers.title_of(r), private_answers.shown(book.session, json.loads(r.messages))[-1]["content"]) for r in rows]


@pytest.mark.parametrize("edit_on_b", [False, True])
def test_two_devices_each_read_one_copy_of_a_held_chat(keyed, edit_on_b):
    a, b, sync, keys = _paired(keyed)
    #: May count one conflict: the note arriving shuts B's own copy of the chat just before A's changed one lands.
    sync(b)
    if edit_on_b:
        keys.at(b)
        change(b, every(b, Conversation)[0], 9, pinned=False)
    for book in (a, b, a):
        assert sync(book)["conflicts"] == 0
    for book in (a, b):
        assert _reads(book, keys) == [("Blue gate at Quokkatown station", QUOTING)]


def test_a_shut_device_keeps_its_own_held_answer(keyed, monkeypatch):
    a, b, sync, keys = _paired(keyed)
    sync(b)
    keys.at(b)
    before = [(r.title, r.messages, r.sealed_title) for r in every(b, Conversation)]
    keys.at(a)
    row = every(a, Conversation)[0]
    more = [*json.loads(row.messages), {"role": "user", "content": "again"}, {"role": "assistant", "content": QUOTING}]
    change(a, row, 12, messages=json.dumps(more))
    #: B pulls with its own vault shut.
    monkeypatch.setattr(keys, "at", lambda book: vault.close() if book is b else vault.set_key(keys.own[book.dir]))
    sync(b)
    b.session.expire_all()
    assert [(r.title, r.messages, r.sealed_title) for r in b.session.scalars(select(Conversation))] == before
