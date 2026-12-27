"""An answer that quotes what is private is sealed with it and comes back at unlock, never deleted (L-general-8440).

An ordinary document moved into a private space left the chat answers that quoted it readable. A note's were emptied for
good, so its owner lost them with nothing to undo.
"""

import json

import pytest

from tessellate.ai import chat_recall
from tessellate.core import crypto, deps, spacelock, vault
from tessellate.core.database import AskTurn, Conversation
from tessellate.entry import private_answers

PASSWORD = "first-pass"
WORDS = "The spare key hangs behind the blue gate at Quokkatown station."
ANSWER = "It hangs behind the blue gate at Quokkatown station, and bread wants a long proof."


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
    opened = client.post("/private-spaces/unlock", json={"secret": PASSWORD})
    assert opened.status_code == 200


def _made(client, kind):
    if kind == "note":
        return client.post("/entries", json={"content": WORDS}).json()["id"]
    return client.post("/documents", json={"title": "Keys", "content": WORDS}).json()["id"]


def _source(kind, ref_id):
    return {"id": ref_id, "kind": kind, "kind_source": "documents", "title": "Keys"} if kind == "document" else {"id": ref_id}


def _seed(session, kind, ref_id, open_note):
    ref = f"document:documents:{ref_id}" if kind == "document" else ref_id
    turn = AskTurn(question="where is it", answer=ANSWER, raw_result_ids=json.dumps([ref, open_note]))
    chat = Conversation(title="keys", messages=json.dumps([
        {"role": "user", "content": "where is it"},
        {"role": "assistant", "content": ANSWER, "raw_results": [_source(kind, ref_id), {"id": open_note}], "thinking": WORDS, "tokens": 9},
        {"role": "user", "content": "and bread"},
        {"role": "assistant", "content": "A long proof.", "raw_results": [{"id": open_note}]},
    ]))
    session.add_all([turn, chat])
    session.commit()
    return turn.id, chat.id


def _move(client, kind, ref_id, space, **more):
    if kind == "note":
        done = client.post(f"/spaces/{space}/move-notes", json={"ids": [ref_id], **more})
    else:
        done = client.post(f"/spaces/{space}/move", json={"kind": kind, "ids": [ref_id], **more})
    assert done.status_code == 200, done.text


@pytest.fixture(params=["note", "document"])
def moved(request, client, session, space):
    kind = request.param
    ref_id, open_note = _made(client, kind), client.post("/entries", json={"content": "Bread wants a long proof."}).json()["id"]
    turn, chat = _seed(session, kind, ref_id, open_note)
    _move(client, kind, ref_id, space)
    return kind, ref_id, turn, chat


def _raw() -> bytes:
    folder = deps.get_config().data_dir
    return b"".join((folder / n).read_bytes() for n in ("tessellate.db", "tessellate.db-wal") if (folder / n).exists()).lower()


def _reads(client, turn, chat):
    ask, saved = client.get(f"/ask-history/{turn}").json(), client.get(f"/conversations/{chat}").json()["messages"]
    return ask, saved


def test_shut_it_says_so_and_none_of_it_is_left_in_the_file(client, moved):
    _kind, _id, turn, chat = moved
    locked = client.post("/private-spaces/lock").json()
    assert locked == {"open": False}
    ask, saved = _reads(client, turn, chat)
    assert ask["answer"] == ask["answer_preview"] == private_answers.HELD
    assert ask["raw_results"] == [] and ask["omitted_results"] == 0
    assert saved[1] == {"role": "assistant", "content": private_answers.HELD, "tokens": 9, "shut": True}
    assert saved[3]["content"] == "A long proof."
    assert b"quokkatown" not in _raw()
    _unlock(client)
    ask, saved = _reads(client, turn, chat)
    assert ask["answer"] == saved[1]["content"] == ANSWER


def test_open_it_is_whole_again_with_its_sources(client, moved):
    kind, ref_id, turn, chat = moved
    ask, saved = _reads(client, turn, chat)
    assert ask["answer"] == ANSWER
    assert [(r.get("kind") == "document", r["id"]) for r in ask["raw_results"]][0] == (kind == "document", ref_id)
    assert saved[1]["content"] == ANSWER and len(saved[1]["raw_results"]) == 2 and saved[1]["thinking"] == WORDS
    #: The next question tells the AI the plain line in its place, and no other reader has the words at all.
    assert saved[1]["stand_in"] == private_answers.HELD and "sealed" not in saved[1]


def test_no_other_reader_has_the_words(client, session, moved):
    _kind, _id, _turn, chat = moved
    row = session.get(Conversation, chat)
    assert "Quokkatown" not in row.messages
    assert "Quokkatown" not in json.dumps(chat_recall._messages(row))
    for path in ("/conversations?q=Quokkatown", "/ask-history?q=Quokkatown", "/library?q=Quokkatown"):
        said = client.get(path).text.replace("q=Quokkatown", "")
        assert "blue gate" not in said, path


def test_moved_out_and_made_ordinary_it_is_an_ordinary_answer_again(client, session, moved):
    kind, ref_id, turn, chat = moved
    _move(client, kind, ref_id, "default", keep_private=False)
    session.expire_all()
    held = session.get(AskTurn, turn)
    assert (held.answer, held.sealed_answer) == (ANSWER, "")
    reply = json.loads(session.get(Conversation, chat).messages)[1]
    assert reply["content"] == ANSWER and "sealed" not in reply and "redacted" not in reply


def test_an_answer_that_quotes_two_waits_for_both(client, session, space):
    note, doc = _made(client, "note"), _made(client, "document")
    turn, _chat = _seed(session, "note", note, doc)
    _move(client, "note", note, space)
    _move(client, "document", doc, space)
    _move(client, "note", note, "default", keep_private=False)
    session.expire_all()
    assert session.get(AskTurn, turn).answer == private_answers.HELD
    _move(client, "document", doc, "default", keep_private=False)
    session.expire_all()
    assert session.get(AskTurn, turn).answer == ANSWER


def test_a_document_and_a_note_of_the_same_number_are_two_things(client, session, space):
    note, doc = client.post("/entries", json={"content": "Bread wants a long proof."}).json()["id"], _made(client, "document")
    assert note == doc
    turn = AskTurn(question="bread", answer="A long proof.", raw_result_ids=json.dumps([note]))
    session.add(turn)
    session.commit()
    _move(client, "document", doc, space)
    session.expire_all()
    assert session.get(AskTurn, turn.id).answer == "A long proof."


def test_an_edit_and_the_suggestions_of_a_held_answer_are_sealed_with_it(client, session, moved):
    chat = moved[3]
    edited = client.put(f"/conversations/{chat}/turns/0/answer", json={"content": "Behind the blue gate."})
    assert edited.status_code == 200
    client.put(f"/conversations/{chat}/turns/0/followups", json={"followups": ["Who hung it at the gate?"]})
    session.expire_all()
    assert "gate" not in session.get(Conversation, chat).messages
    saved = client.get(f"/conversations/{chat}").json()["messages"][1]
    assert (saved["content"], saved["edited"], saved["followups"]) == ("Behind the blue gate.", True, ["Who hung it at the gate?"])
    client.post("/private-spaces/lock")
    refused = client.put(f"/conversations/{chat}/turns/0/answer", json={"content": "x"})
    assert refused.status_code == 423


def test_a_new_vault_key_opens_it(client, session, moved):
    old, new = vault._dek, crypto.new_dek()
    private_answers.rekey(session, lambda v: crypto.encrypt(new, crypto.decrypt(old, v)))
    session.commit()
    vault.set_key(new)
    ask, saved = _reads(client, *moved[2:])
    assert ask["answer"] == saved[1]["content"] == ANSWER


def test_under_a_key_that_is_gone_it_says_its_words_are_gone(client, moved):
    vault.set_key(crypto.new_dek())
    ask, saved = _reads(client, *moved[2:])
    assert ask["answer"] == saved[1]["content"] == private_answers.PRIVATE_ANSWER_REDACTED
