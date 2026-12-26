"""Every write of a chat is looked through for what is private now, and never loses a held answer (L-general-8440).

Sealing ran only as a note was shut away, so words that arrived later were kept in the clear: a regenerated answer's
earlier versions, a follow-up that repeated them, a chat saved from a screen still showing them.
"""

import json

import pytest

from tessellate.core import deps, spacelock, vault
from tessellate.core.database import AskTurn, Conversation, Vault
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
    done = client.post("/private-spaces/unlock", json={"secret": PASSWORD})
    assert done.status_code == 200, done.text


def _lock(client):
    done = client.post("/private-spaces/lock")
    assert done.status_code == 200, done.text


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
    done = client.post(f"/spaces/{space}/move-notes", json={"ids": [note]})
    assert done.status_code == 200, done.text
    return note, chat


def _regenerate(client, chat, answer):
    shown = _messages(client, chat)[-1]["content"]
    body = {**_turn("where is it", answer), "prior_versions": [{"text": shown, "sources": [], "made_at": ""}]}
    return client.put(f"/conversations/{chat}/turns/last", json=body)


@pytest.mark.parametrize("earlier", [ANSWER, "Blue gate."])
def test_an_answer_asked_again_keeps_its_earlier_versions_held(client, space, earlier):
    note = client.post("/entries", json={"content": WORDS}).json()["id"]
    chat = client.post("/conversations", json=_turn("where is it", earlier, note)).json()["id"]
    done = client.post(f"/spaces/{space}/move-notes", json={"ids": [note]})
    assert done.status_code == 200, done.text
    assert _regenerate(client, chat, "I could not find that.").status_code == 200
    _lock(client)
    reply = _messages(client, chat)[1]
    assert reply["content"] == private_answers.HELD and "versions" not in reply
    assert earlier.lower().encode() not in _raw()
    _unlock(client)
    assert [v["text"] for v in _messages(client, chat)[1]["versions"]] == [earlier, "I could not find that."]


def test_a_follow_up_that_repeats_the_words_is_held(client, moved):
    _note, chat = moved
    done = client.post(f"/conversations/{chat}/turns", json=_turn("say that again", "As I said: " + ANSWER))
    assert done.status_code == 200, done.text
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
    done = client.post("/auth/unlock-vault", json={"password": PASSWORD})
    assert done.status_code == 200, done.text
    _lock(client)
    assert _messages(client, late)[1]["content"] == private_answers.HELD
    assert json.dumps(_messages(client, late)).count("Quokkatown") == 0


@pytest.fixture
def two_turns(client, moved):
    """The held turn first, an ordinary one after it, and the private space shut."""
    note, chat = moved
    done = client.post(f"/conversations/{chat}/turns", json=_turn("and bread", "A long proof."))
    assert done.status_code == 200, done.text
    _lock(client)
    return note, chat


def _still_whole(client, chat):
    _unlock(client)
    assert _messages(client, chat)[1]["content"] == ANSWER


def test_asking_again_over_an_answer_that_cannot_be_read_writes_over_nothing(client, moved):
    _note, chat = moved
    _lock(client)
    #: Not refused, which lost the new answer: it is saved after the held one.
    done = _regenerate(client, chat, "I could not find that.")
    assert done.status_code == 200, done.text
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
    done = client.post("/conversations/restore", json=gone)
    assert done.status_code == 201, done.text
    _still_whole(client, fork)
    assert _messages(client, chat)[1]["content"] == ANSWER


def test_a_sync_clash_keeps_this_computers_held_answer_as_a_copy():
    """Two held answers read alike, so only what is sealed tells them apart."""
    reply = {"role": "assistant", "content": private_answers.HELD, private_answers.SEALED: "mmenc1:here"}
    mine = {"title": "keys", "messages": [reply]}
    theirs = {"messages": [{**reply, private_answers.SEALED: "mmenc1:there"}]}
    assert sync_chats.Chats().spare(None, mine, theirs) is not None
    assert sync_chats.Chats().spare(None, mine, mine) is None


# Goals, reminders and contacts ----------------------------------------------------------------------------------------


def _goal(client):
    body = {"title": "Zebrafish quotient plan", "items": [{"text": "Narwhal ledger errand"}]}
    return client.post("/goals", json=body).json()["id"]


def _reminder(client):
    return client.post("/reminders", json={"text": "Narwhal ledger errand", "due_at": "2027-03-01T09:00:00Z"}).json()["id"]


def _contact(client):
    return client.post("/contacts", json={"name": "Perpetua Quillfeather"}).json()["id"]


THINGS = {
    "goal": (_goal, "You have one open goal: [**Zebrafish quotient plan**](#/notes/goals/{id}), 0 of 1 done.", b"zebrafish quotient"),
    "step": (_goal, "Your next step is the Narwhal ledger errand.", b"narwhal ledger"),
    "reminder": (_reminder, "One reminder is due: Narwhal ledger errand.", b"narwhal ledger"),
    "contact": (_contact, "That was Perpetua Quillfeather.", b"perpetua quillfeather"),
}
KIND = {"goal": "goal", "step": "goal", "reminder": "reminder", "contact": "contact"}


@pytest.fixture(params=list(THINGS))
def thing(request, client, session):
    make, said, words = THINGS[request.param]
    ref = make(client)
    said = said.format(id=ref)
    chat = client.post("/conversations", json=_turn("what is there", said)).json()["id"]
    turn = AskTurn(question="what is there", answer=said)
    session.add(turn)
    session.commit()
    return KIND[request.param], ref, said, words, chat, turn.id


def _answers(client, chat, turn):
    return [_messages(client, chat)[1]["content"], client.get(f"/ask-history/{turn}").json()["answer"]]


def _move(client, space, kind, ref):
    moved = client.post(f"/spaces/{space}/move", json={"kind": kind, "ids": [ref]})
    assert moved.status_code == 200, moved.text


def test_an_answer_quoting_a_thing_moved_into_a_private_space_is_held(client, space, thing):
    kind, ref, said, words, chat, turn = thing
    _move(client, space, kind, ref)
    _lock(client)
    assert _answers(client, chat, turn) == [private_answers.HELD] * 2
    assert words not in _raw()
    _unlock(client)
    assert _answers(client, chat, turn) == [said] * 2


def test_and_one_saved_after_it_went_private_is_held_too(client, space, thing):
    kind, ref, said, _words, _chat, _turn_id = thing
    _move(client, space, kind, ref)
    late = client.post("/conversations", json=_turn("again", said)).json()["id"]
    _lock(client)
    assert _messages(client, late)[1]["content"] == private_answers.HELD


def test_and_is_released_when_the_thing_is_ordinary_again(client, session, space, thing):
    kind, ref, said, _words, chat, turn = thing
    _move(client, space, kind, ref)
    back = client.put(f"/spaces/{space}/private", json={"private": False, "keep_private": False})
    assert back.status_code == 200, back.text
    session.expire_all()
    assert session.get(AskTurn, turn).answer == said
    assert json.loads(session.get(Conversation, chat).messages)[1]["content"] == said


def test_a_contact_made_private_by_itself_takes_its_answer_and_gives_it_back(client, session):
    ref = _contact(client)
    chat = client.post("/conversations", json=_turn("who", "That was Perpetua Quillfeather.")).json()["id"]
    done = client.post(f"/contacts/{ref}/privacy", json={"private": True})
    assert done.status_code == 200, done.text
    session.expire_all()
    assert json.loads(session.get(Conversation, chat).messages)[1]["content"] == private_answers.HELD
    done = client.post(f"/contacts/{ref}/privacy", json={"private": False})
    assert done.status_code == 200, done.text
    session.expire_all()
    assert json.loads(session.get(Conversation, chat).messages)[1]["content"] == "That was Perpetua Quillfeather."


def test_a_notes_reminder_takes_its_answer_with_the_note_and_gives_it_back(client, session):
    note = client.post("/entries", json={"content": "Bread."}).json()["id"]
    made = client.post("/reminders", json={"text": "Narwhal ledger errand", "due_at": "2027-03-01T09:00:00Z", "entry_id": note})
    assert made.status_code < 300, made.text
    chat = client.post("/conversations", json=_turn("due?", "Due: Narwhal ledger errand.")).json()["id"]
    for private, said in ((True, private_answers.HELD), (False, "Due: Narwhal ledger errand.")):
        done = client.post(f"/entries/{note}/privacy", json={"private": private})
        assert done.status_code == 200, done.text
        session.expire_all()
        assert json.loads(session.get(Conversation, chat).messages)[1]["content"] == said


def test_the_look_through_at_unlock_finds_answers_quoting_a_goal_shut_before(client, session, space, monkeypatch):
    ref = _goal(client)
    said = f"[**Zebrafish quotient plan**](#/notes/goals/{ref})"
    chat = client.post("/conversations", json=_turn("goals?", said)).json()["id"]
    with monkeypatch.context() as older:
        older.setattr(private_answers, "hold", lambda *_: 0)
        _move(client, space, "goal", ref)
    session.query(Vault).one().answers_checked_at = None
    session.commit()
    with vault.acting_for(client.headers["X-Auth-Token"]):
        private_answers.sweep(session)
        session.commit()
    session.expire_all()
    assert json.loads(session.get(Conversation, chat).messages)[1]["content"] == private_answers.HELD


# Titles ---------------------------------------------------------------------------------------------------------------


def _listed(client, chat):
    """The chat's name in every place that lists it."""
    rows = {"list": client.get("/conversations").json(), "library": client.get("/library?kind=chat").json()["items"]}
    named = [row["title"] for rows_ in rows.values() for row in rows_ if row["id"] == chat and row.get("kind", "chat") == "chat"]
    return [*named, client.get(f"/conversations/{chat}").json()["title"]]


TITLE = "Blue gate at Quokkatown station key"


@pytest.mark.parametrize("renamed_first", [True, False])
def test_a_title_that_quotes_is_held_with_its_replies_and_comes_back(client, session, space, renamed_first):
    note = client.post("/entries", json={"content": WORDS}).json()["id"]
    chat = client.post("/conversations", json=_turn("where is it", ANSWER, note)).json()["id"]

    def rename():
        done = client.put(f"/conversations/{chat}", json={"title": TITLE})
        assert done.status_code == 200, done.text

    def move():
        done = client.post(f"/spaces/{space}/move-notes", json={"ids": [note]})
        assert done.status_code == 200, done.text

    for step in (rename, move) if renamed_first else (move, rename):
        step()
    assert _listed(client, chat) == [TITLE] * 3
    _lock(client)
    assert _listed(client, chat) == [private_answers.TITLE_HELD] * 3
    assert "Quokkatown" not in client.get("/conversations?q=Quokkatown").text.replace("q=Quokkatown", "")
    assert b"quokkatown" not in _raw()
    #: Deleted and undone while shut, it is still there to come back.
    gone = client.delete(f"/conversations/{chat}").json()["restore"]
    done = client.post("/conversations/restore", json=gone)
    assert done.status_code == 201, done.text
    _unlock(client)
    assert _listed(client, chat) == [TITLE] * 3
    done = client.post("/spaces/default/move-notes", json={"ids": [note], "keep_private": False})
    assert done.status_code == 200, done.text
    session.expire_all()
    row = session.get(Conversation, chat)
    assert (row.title, row.sealed_title) == (TITLE, "")


def test_a_title_that_is_the_question_or_an_ordinary_name_stays(client, moved):
    _note, chat = moved
    other = client.post("/conversations", json=_turn("bread", "A long proof.")).json()["id"]
    for conversation, title in ((chat, "where is it"), (other, "Weekend baking")):
        done = client.put(f"/conversations/{conversation}", json={"title": title})
        assert done.status_code == 200, done.text
        _lock(client)
        assert client.get(f"/conversations/{conversation}").json()["title"] == title
        _unlock(client)


def test_a_new_title_of_the_persons_own_replaces_a_held_one(client, session, moved):
    _note, chat = moved
    done = client.put(f"/conversations/{chat}", json={"title": TITLE})
    assert done.status_code == 200, done.text
    done = client.put(f"/conversations/{chat}", json={"title": "The key"})
    assert done.status_code == 200, done.text
    _lock(client)
    assert client.get(f"/conversations/{chat}").json()["title"] == "The key"
