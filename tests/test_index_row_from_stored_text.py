"""A note's index row holds the text the notebook holds, not the copy a slow writer has in memory.

A filing job reads a note, the person saves new words, and the job then writes the note's category. Its row used to be
made from the words it had read, so FTS5's 'delete' was given other words than were indexed: "database disk image is
malformed", and every later save of that note failed (found by the contact brief's tests, 2026-12-26)."""

from __future__ import annotations

from sqlalchemy import text

from tessellate.core import deps
from tessellate.core.database import Entry


def _found(word: str) -> list[int]:
    with deps.get_db().session() as session:
        return [row[0] for row in session.execute(text("SELECT rowid FROM search_index WHERE search_index MATCH :w"), {"w": word})]


def test_a_job_that_read_the_note_before_it_was_edited_leaves_it_savable(client):
    note = client.post("/entries", json={"content": "Lanterns by the harbour"}).json()["id"]
    with deps.get_db().session() as job:
        job.expire_on_commit = False
        held = job.get(Entry, note)
        job.commit()
        saved = client.put(f"/entries/{note}", json={"content": "Orchards above the valley"})
        assert saved.status_code == 200, saved.text
        assert "Lanterns" in held.content, "the job still holds the words it read"
        held.pinned = not held.pinned
        job.commit()
    assert _found("orchards") and not _found("lanterns")
    again = client.put(f"/entries/{note}", json={"content": "Third words"})
    assert again.status_code == 200, again.text
    assert _found("third") and not _found("orchards")
