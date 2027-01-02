"""A quiz or deck made from a note that turns private is shut away with it, so no way out of its document shows it."""

import json
import sqlite3
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from tessellate.entry import study_sets
from tessellate.core import crypto, vault
from tessellate.core.database_manager import DatabaseManager
from tessellate.core.database import Conversation, Document, Entry, Space, Vault, impersonate_workspace
from tessellate.entry import manager_private, private_answers, private_files, private_sets, private_space
from tests.test_chat_quiz_route_l283 import _chat, _seed

CARD = ("Where is the secret Harbourside clinic?", "Paris")


def _raw(session, doc) -> str:
    return session.execute(text("SELECT content FROM documents WHERE id = :id"), {"id": doc.id}).scalar()


def _set(client, session, **more):
    note = client.post("/entries", json={"content": "The secret Harbourside clinic is in Paris."}).json()
    record = {"kind": "deck", "name": "Clinic", "retake": "Study flashcards from Clinic", "cards": [CARD]}
    study_sets.keep(session, [{"type": "study", "study": record | {k: [note["id"]] for k in more if more[k]}}])
    doc = next(d for d in session.query(Document) if d.title == "Flashcards: Clinic")
    return session.get(Entry, note["id"]), doc


@pytest.mark.parametrize("with_ids", [True, False])
def test_the_document_is_sealed_with_its_note_and_opens_again_with_it(client, session, unlocked_vault, with_ids):
    note, doc = _set(client, session, notes=with_ids)
    assert manager_private.set_private(session, note, True)
    session.commit()
    session.refresh(doc)
    assert doc.is_private and crypto.is_encrypted(_raw(session, doc))
    #: Unlocked, the owner reads it as any private document of theirs; locked, no way out has its words.
    key = vault.key()
    vault.close()
    for path in (f"/documents/{doc.id}", f"/documents/{doc.id}/export?format=md", "/documents", "/search?q=Harbourside", "/library"):
        body = client.get(path).text
        assert "Harbourside" not in body.replace("q=Harbourside", "").replace('"query":"Harbourside"', ""), path
    vault.set_key(key)
    assert manager_private.set_private(session, note, False)
    session.commit()
    session.refresh(doc)
    assert not doc.is_private and "Harbourside" in doc.content


def test_a_set_from_another_note_is_left_alone(client, session, unlocked_vault):
    _, doc = _set(client, session, notes=True)
    other = client.post("/entries", json={"content": "Buy milk."}).json()
    assert manager_private.set_private(session, session.get(Entry, other["id"]), True)
    session.commit()
    session.refresh(doc)
    assert not doc.is_private


def test_a_set_saved_after_its_note_went_private_is_sealed_as_it_is_written(client, session, unlocked_vault):
    note = client.post("/entries", json={"content": "The secret Harbourside clinic is in Paris."}).json()
    assert manager_private.set_private(session, session.get(Entry, note["id"]), True)
    session.commit()
    study_sets.keep(session, [{"type": "study", "study": {"kind": "deck", "name": "Clinic", "retake": "x", "cards": [CARD], "notes": [note["id"]]}}])
    assert "Harbourside" not in str(session.execute(text("SELECT title, content, properties FROM documents")).all())


def test_a_set_the_person_made_private_stays_private_when_its_note_opens(client, session, unlocked_vault):
    note, doc = _set(client, session, notes=True)
    private_space.switch(session, doc, True)
    for private in (True, False):
        assert manager_private.set_private(session, note, private)
        session.commit()
    session.refresh(doc)
    assert doc.is_private


def test_a_set_whose_note_was_deleted_for_good_is_not_called_private(client, session, unlocked_vault):
    note, doc = _set(client, session, notes=True)
    client.post("/entries", json={"content": "Another."})
    gone = [client.delete(f"/entries/{note.id}{path}").status_code for path in ("", "/purge")]
    assert all(code < 300 for code in gone), gone
    other = client.post("/entries", json={"content": "Kept shut."}).json()
    assert manager_private.set_private(session, session.get(Entry, other["id"]), True)
    session.commit()
    card = next(i for i in client.get("/library").json()["items"] if i["title"] == "Flashcards: Clinic")
    assert "private" not in card["detail"] and "Harbourside" in card["preview"]


def test_a_search_of_the_bin_counts_a_held_set_and_cannot_find_it_by_its_words(client, session, unlocked_vault):
    """The count beside the bin dropped by one as soon as something was typed."""
    note, doc = _set(client, session, notes=True)
    binned = client.delete(f"/documents/{doc.id}")
    assert binned.status_code < 300
    session.query(Entry).filter_by(id=note.id).update({"is_private": True})  # by an older version: the set was not sealed with it
    session.commit()
    counts = [client.get(f"/library{q}").json()["counts"].get("archived") for q in ("", "?q=zebra", "?q=Harbourside")]
    assert counts == [1, 1, 1]
    found = client.get("/library?q=Harbourside").json()["items"]
    assert not [item for item in found if item["title"] == doc.title]


@pytest.mark.parametrize(("start", "then"), [("quiz me on lecture 5", "skip"), ("study flashcards from lecture 5", "next"), ("true or false quiz on lecture 5", "true")])
def test_no_turn_of_a_quiz_or_a_card_run_keeps_a_private_notes_words(client, session, unlocked_vault, monkeypatch, start, then):
    """Only a quiz's first turn names its note, and "The answer was: operating system" is too short to be a quote."""
    _seed(session, monkeypatch)
    history, messages, said = [], [], start
    for _ in range(6):
        turn = _chat(client, said, history)
        history.append({"question": said, "answer": turn["text"]})
        cited = [s for e in turn.get("grounding", []) for s in e.get("sentences") or []]
        messages += [{"role": "user", "content": said}, {"role": "assistant", "content": turn["text"], "sentence_grounding": cited}]
        said = then
    messages += [{"role": "user", "content": "thanks"}, {"role": "assistant", "content": "Any time."}]
    session.add(Conversation(title="Study", messages=json.dumps(messages)))
    session.commit()
    note = next(e for e in session.query(Entry) if "Lecture 5" in e.content)
    assert manager_private.set_private(session, note, True)
    session.commit()
    replies = [m for m in json.loads(session.query(Conversation).one().messages) if m["role"] == "assistant"]
    assert [m["content"] for m in replies if not m.get("redacted")] == ["Any time."]


def test_the_next_unlock_seals_a_set_an_older_version_left_readable(client, session, unlocked_vault):
    note, doc = _set(client, session)
    shut, private_sets.shut = private_sets.shut, lambda *_: None
    try:
        assert manager_private.set_private(session, note, True)
    finally:
        private_sets.shut = shut
    session.commit()
    assert "Harbourside" in _raw(session, doc)
    private_files.seal_legacy()
    assert crypto.is_encrypted(_raw(session, doc))


#: A quiz saved in a chat: only its first turn has the question's words, and none names the note.
RUN = [
    {"role": "assistant", "content": f"I made one flashcard from [**Clinic**](#/notes/9):\n\n**Q:** {CARD[0]}\n**A:** {CARD[1]}\n"},
    {"role": "user", "content": "study flashcards from Clinic"},
    {"role": "assistant", "content": f"**Flashcards from Clinic** · 1 of 2\n\n{CARD[0]}"},
    {"role": "user", "content": "next"},
    {"role": "assistant", "content": "The answer was: Paris\n\n**Flashcards from Clinic** · 2 of 2"},
    {"role": "user", "content": "thanks"},
    {"role": "assistant", "content": "Any time."},
]


def _chat_kept(session, space="default") -> int:
    chat = Conversation(title="Study", messages=json.dumps(RUN), workspace_id=space)
    session.add(chat)
    session.commit()
    return chat.id


def _said(session, chat_id) -> list[str]:
    session.expire_all()
    with impersonate_workspace(session, ""):
        return [m["content"] for m in json.loads(session.get(Conversation, chat_id).messages) if m["role"] == "assistant" and not m.get("redacted")]


def test_a_chat_in_another_space_keeps_none_of_it_and_a_private_spaces_own_chat_is_left(client, session, unlocked_vault):
    note, _ = _set(client, session, notes=True)
    session.add(Space(id="shut", name="Shut", is_private=True))
    session.commit()
    other, own = _chat_kept(session, "work"), _chat_kept(session, "shut")
    with impersonate_workspace(session, "default"):
        assert manager_private.set_private(session, note, True)
        session.commit()
    assert _said(session, other) == ["Any time."]
    assert len(_said(session, own)) == 4


def test_a_deck_made_private_by_itself_takes_its_chat_with_it_and_leaves_its_open_notes_answers(client, session, unlocked_vault):
    _, doc = _set(client, session, notes=True)
    chat = _chat_kept(session)
    answer = Conversation(title="Where", messages=json.dumps([{"role": "assistant", "content": "The secret Harbourside clinic is in Paris."}]))
    session.add(answer)
    private_space.switch(session, doc, True)
    session.commit()
    assert _said(session, chat) == ["Any time."]
    assert _said(session, answer.id) == ["The secret Harbourside clinic is in Paris."]


@pytest.mark.parametrize("shut", ["note", "deck"])
def test_the_next_unlock_redacts_the_quiz_turns_an_older_version_left_once(client, session, open_vault, monkeypatch, shut):
    note, doc = _set(client, session, notes=True)
    session.query(Vault).one().answers_checked_at = None  # as the auto-migrator leaves an older notebook's
    chat = _chat_kept(session)
    with monkeypatch.context() as old:
        old.setattr(private_answers, "hold", lambda *_: 0)
        private_space.switch(session, note if shut == "note" else doc, True)
        session.commit()
    assert len(_said(session, chat)) == 4
    private_files.seal_legacy()
    assert _said(session, chat) == ["Any time."]
    with monkeypatch.context() as unlooked:  # kept without the look every write gets, to see the sweep alone
        unlooked.setattr(private_answers, "private_now", lambda *_: private_answers.Shut())
        later = _chat_kept(session)
    private_files.seal_legacy()
    assert len(_said(session, later)) == 4, "the look through every chat is done once"


def test_an_older_notebooks_vault_gets_the_column_empty_and_a_new_vault_is_done(tmp_path):
    db = DatabaseManager(tmp_path / "old.db")
    with db.engine.begin() as connection:
        connection.execute(text("INSERT INTO vault (kdf_salt, wrapped_dek, created_at) VALUES (x'00', x'00', '2026-01-01')"))
        connection.execute(text("ALTER TABLE vault DROP COLUMN answers_checked_at"))
    db.engine.dispose()
    again = DatabaseManager(tmp_path / "old.db")
    with again.session() as session:
        assert session.query(Vault).one().answers_checked_at is None
        session.add(Vault(kdf_salt=b"s", wrapped_dek=b"w"))
        session.flush()
        assert session.query(Vault).order_by(Vault.id.desc()).first().answers_checked_at is not None


def test_an_old_set_from_an_open_note_is_given_its_notes_at_an_unlock_and_then_follows_them(client, session, unlocked_vault):
    note, doc = _set(client, session)
    other = client.post("/entries", json={"content": "Kept shut."}).json()
    assert manager_private.set_private(session, session.get(Entry, other["id"]), True)
    session.commit()
    kept = doc.updated_at
    private_files.seal_legacy()
    session.expire_all()
    assert study_sets.marked(doc)["notes"] == [note.id] and not doc.is_private and doc.updated_at == kept
    assert manager_private.set_private(session, note, True)
    session.commit()
    assert crypto.is_encrypted(_raw(session, doc))


def test_a_set_that_may_come_from_a_note_no_key_opens_is_not_given_any(client, session, unlocked_vault):
    _, doc = _set(client, session)
    other = client.post("/entries", json={"content": "Kept shut."}).json()
    assert manager_private.set_private(session, session.get(Entry, other["id"]), True)
    session.commit()
    session.execute(text("UPDATE entries SET content = :c WHERE id = :i"), {"c": crypto.encrypt(crypto.new_dek(), "Kept shut."), "i": other["id"]})
    session.commit()
    private_files.seal_legacy()
    session.expire_all()
    assert "notes" not in study_sets.marked(doc)


def test_a_card_with_a_blank_is_known_by_its_own_words(client, session, unlocked_vault):
    question = "Fill the gap: ____: counts the crates by hand"
    study_sets.keep(session, [{"type": "study", "study": {"kind": "quiz", "name": "Crates", "retake": "Quiz me on Crates", "cards": [(question, "Quillon")]}}])
    said = Conversation(title="Q", messages=json.dumps([{"role": "assistant", "content": f"**Quiz on Crates** · question 1 of 1\n\n{question}"}]))
    session.add(said)
    private_space.switch(session, session.query(Document).one(), True)
    session.commit()
    assert _said(session, said.id) == []


def test_the_revision_leaves_an_older_vault_unchecked_and_goes_back(tmp_path):
    db, root = tmp_path / "old.db", Path(__file__).resolve().parents[1]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "migrations"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db}")
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE vault (id INTEGER PRIMARY KEY, created_at DATETIME)")
    con.execute("INSERT INTO vault (created_at) VALUES ('2026-01-01')")
    con.commit()
    command.stamp(config, "c9e4a7b2f5d8")
    command.upgrade(config, "d4f7b2a9c6e1")
    assert con.execute("SELECT created_at, answers_checked_at FROM vault").fetchall() == [("2026-01-01", None)]
    command.downgrade(config, "c9e4a7b2f5d8")
    assert con.execute("SELECT * FROM vault").fetchall() == [(1, "2026-01-01")]
    con.close()
