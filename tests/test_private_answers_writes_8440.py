"""Every write of a chat is looked through for what is private now, and never loses a held answer (L-general-8440).

Sealing ran only as a note was shut away, so words that arrived later were kept in the clear: a regenerated answer's
earlier versions, a follow-up that repeated them, a chat saved from a screen still showing them.
"""

import json

import pytest

from tessellate.core import deps, spacelock, vault
from tessellate.entry import private_answers, sync_chats

PASSWORD = "first-pass"
WORDS = "The spare key hangs behind the blue gate at Quokkatown station."
ANSWER = "It hangs behind the blue gate at Quokkatown station."


@pytest.fixture(autouse=True)
def signed_in(client):
    spacelock.close_all()
    client.headers["X-Auth-Token"] = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    yield
    spacelock.close_all()


@pytest.fixture
def space(client):
    made = client.post("/spaces", json={"name": "Shed", "is_private": True}).json()["id"]
    _unlock(client)
    return made


def _unlock(client):
    assert client.post("/private-spaces/unlock", json={"secret": PASSWORD}).status_code == 200


def _lock(client):
    assert client.post("/private-spaces/lock").status_code == 200


def _raw() -> bytes:
    folder = deps.get_config().data_dir
    return b"".join((folder / n).read_bytes() for n in ("tessellate.db", "tessellate.db-wal") if (folder / n).exists()).lower()


def _turn(question, answer, note=None):
    return {"question": question, "answer": answer, **({"raw_results": [{"id": note}]} if note else {})}


def _messages(client, chat):
    return client.get(f"/conversations/{chat}").json()["messages"]


@pytest.fixture
def moved(client, space):
    note = client.post("/entries", json={"content": WORDS}).json()["id"]
    chat = client.post("/conversations", json=_turn("where is it", ANSWER, note)).json()["id"]
    assert client.post(f"/spaces/{space}/move-notes", json={"ids": [note]}).status_code == 200
    return note, chat


def _regenerate(client, chat, answer):
    shown = _messages(client, chat)[-1]["content"]
    body = {**_turn("where is it", answer), "prior_versions": [{"text": shown, "sources": [], "made_at": ""}]}
    return client.put(f"/conversations/{chat}/turns/last", json=body)


@pytest.mark.parametrize("earlier", [ANSWER, "Blue gate."])
def test_an_answer_asked_again_keeps_its_earlier_versions_held(client, space, earlier):
    note = client.post("/entries", json={"content": WORDS}).json()["id"]
    chat = client.post("/conversations", json=_turn("where is it", earlier, note)).json()["id"]
    assert client.post(f"/spaces/{space}/move-notes", json={"ids": [note]}).status_code == 200
    assert _regenerate(client, chat, "I could not find that.").status_code == 200
    _lock(client)
    reply = _messages(client, chat)[1]
    assert reply["content"] == private_answers.HELD and "versions" not in reply
    assert earlier.lower().encode() not in _raw()
    _unlock(client)
    assert [v["text"] for v in _messages(client, chat)[1]["versions"]] == [earlier, "I could not find that."]


def test_a_follow_up_that_repeats_the_words_is_held(client, moved):
    _note, chat = moved
    assert client.post(f"/conversations/{chat}/turns", json=_turn("say that again", "As I said: " + ANSWER)).status_code == 200
    _lock(client)
    assert _messages(client, chat)[3]["content"] == private_answers.HELD
    assert b"quokkatown station" not in _raw()


def test_a_chat_saved_after_the_note_went_private_is_held(client, moved):
    note, _chat = moved
    late = client.post("/conversations", json=_turn("again?", "Behind the gate.", note)).json()["id"]
    _lock(client)
    assert _messages(client, late)[1]["content"] == private_answers.HELD


def test_a_write_with_the_vault_shut_is_looked_at_on_the_next_unlock(client, moved):
    _note, _chat = moved
    vault.close()
    late = client.post("/conversations", json=_turn("again?", ANSWER)).json()["id"]
    assert client.post("/auth/unlock-vault", json={"password": PASSWORD}).status_code == 200
    _lock(client)
    assert _messages(client, late)[1]["content"] == private_answers.HELD
    assert json.dumps(_messages(client, late)).count("Quokkatown") == 0


@pytest.fixture
def two_turns(client, moved):
    """The held turn first, an ordinary one after it, and the private space shut."""
    note, chat = moved
    assert client.post(f"/conversations/{chat}/turns", json=_turn("and bread", "A long proof.")).status_code == 200
    _lock(client)
    return note, chat


def _still_whole(client, chat):
    _unlock(client)
    assert _messages(client, chat)[1]["content"] == ANSWER


def test_asking_again_over_an_answer_that_cannot_be_read_is_refused(client, moved):
    _note, chat = moved
    _lock(client)
    refused = _regenerate(client, chat, "I could not find that.")
    assert (refused.status_code, refused.json()["detail"]) == (423, "Unlock your private notes and spaces first.")
    _still_whole(client, chat)


@pytest.mark.parametrize("from_turn", [0, 1])
def test_editing_a_question_cuts_no_answer_that_cannot_be_read(client, two_turns, from_turn):
    _note, chat = two_turns
    cut = client.post(f"/conversations/{chat}/truncate", json={"from_turn": from_turn})
    #: A cut after the held turn loses nothing that is held.
    assert cut.status_code == (423 if from_turn == 0 else 200)
    _still_whole(client, chat)


def test_a_copy_and_a_deleted_chat_undone_keep_the_held_answer(client, two_turns):
    _note, chat = two_turns
    fork = client.post(f"/conversations/{chat}/fork", json={}).json()["id"]
    gone = client.delete(f"/conversations/{chat}").json()["restore"]
    assert client.post("/conversations/restore", json=gone).status_code == 201
    _still_whole(client, fork)
    assert _messages(client, chat)[1]["content"] == ANSWER


def test_a_sync_clash_keeps_this_computers_held_answer_as_a_copy():
    """Two held answers read alike, so only what is sealed tells them apart."""
    reply = {"role": "assistant", "content": private_answers.HELD, private_answers.SEALED: "mmenc1:here"}
    mine = {"title": "keys", "messages": [reply]}
    theirs = {"messages": [{**reply, private_answers.SEALED: "mmenc1:there"}]}
    assert sync_chats.Chats().spare(None, mine, theirs) is not None
    assert sync_chats.Chats().spare(None, mine, mine) is None
