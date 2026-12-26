"""A quiz or deck made from a note that turns private is shut away with it, so no way out of its document shows it."""

import json

import pytest
from sqlalchemy import text

from tessellate.entry import study_sets
from tessellate.core import crypto, vault
from tessellate.core.database import Conversation, Document, Entry
from tessellate.entry import manager_private, private_files, private_sets, private_space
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
