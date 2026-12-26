"""A quiz or deck made from a note that turns private is shut away with it, so no way out of its document shows it."""

import pytest
from sqlalchemy import text

from tessellate.entry import study_sets
from tessellate.core import crypto, vault
from tessellate.core.database import Document, Entry
from tessellate.entry import manager_private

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
        assert "Harbourside" not in client.get(path).text.replace("q=Harbourside", "").replace('"query":"Harbourside"', ""), path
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
