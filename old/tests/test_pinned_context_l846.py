"""A note pinned as AI context rides every chat and agent turn, small and budgeted (L-chat-846).

The flag is `Entry.pinned_context` (set by the note's PUT, at most `MAX_PINNED` at once); `chat_pinned` reads it, the
prompt renders each in `PINNED_NOTE_CHARS`, and a private or binned note never rides. Fake transport: no model runs.
"""

from __future__ import annotations

from tessellate.ai import agent_turn, librarian
from tessellate.api import chat_pinned, chat_service
from tessellate.core.database import Entry


def _made(client, text="a note about gardens"):
    return client.post("/entries", json={"content": text, "category": "General"}).json()["id"]


def _pin(client, entry_id, on=True):
    return client.put(f"/entries/{entry_id}", json={"pinned_context": on})


def test_the_flag_is_set_read_back_and_cleared(client):
    entry_id = _made(client)
    assert client.get(f"/entries/{entry_id}").json()["pinned_context"] is False
    assert _pin(client, entry_id).status_code == 200
    assert client.get(f"/entries/{entry_id}").json()["pinned_context"] is True
    _pin(client, entry_id, False)
    assert client.get(f"/entries/{entry_id}").json()["pinned_context"] is False


def test_a_fourth_pin_is_refused_with_a_way_out(client):
    ids = [_made(client, f"note {n}") for n in range(chat_pinned.MAX_PINNED + 1)]
    for entry_id in ids[:-1]:
        assert _pin(client, entry_id).status_code == 200
    refused = _pin(client, ids[-1])
    assert refused.status_code == 409 and "Unpin" in refused.json()["detail"]


def test_a_private_note_cannot_be_pinned_and_a_pinned_one_made_private_drops_out(client, session):
    entry_id = _made(client)
    _pin(client, entry_id)
    entry = session.get(Entry, entry_id)
    entry.is_private = True
    session.commit()
    assert chat_pinned.entries(session, set()) == []
    other = _made(client, "second")
    entry = session.get(Entry, other)
    entry.is_private = True
    session.commit()
    assert _pin(client, other).status_code == 400


def test_a_binned_note_does_not_ride(client, session):
    entry_id = _made(client)
    _pin(client, entry_id)
    session.get(Entry, entry_id).is_deleted = True
    session.commit()
    assert chat_pinned.entries(session, set()) == []


def test_a_pinned_note_is_in_every_turn_ahead_of_the_matches(client, session):
    pinned = _made(client, "my allergies: penicillin and shellfish")
    _made(client, "tomato plants need sun")
    _pin(client, pinned)
    prepared = chat_service._prepare(session, "how do tomato plants grow")
    first = prepared["notes"][0]
    assert first["id"] == pinned and first["pinned"] is True
    assert sum(1 for note in prepared["notes"] if note["id"] == pinned) == 1


def test_a_pinned_note_already_matched_is_not_doubled(client, session):
    pinned = _made(client, "tomato plants need sun")
    _pin(client, pinned)
    prepared = chat_service._prepare(session, "tomato plants")
    assert [note["id"] for note in prepared["notes"]].count(pinned) == 1


def test_the_prompt_clips_a_pinned_note_and_says_it_is_pinned() -> None:
    note = {"id": 7, "content": "x" * 5000, "pinned": True, "category": "General"}
    text = librarian.note_for_prompt(note)
    assert len(text) < librarian.PINNED_NOTE_CHARS + 400
    messages = agent_turn.build_agent_messages("hi", [note])
    assert "(pinned by me)" in messages[-1]["content"]
    assert "(pinned by me)" in librarian.build_messages("hi", [note])[-1]["content"]


def test_the_whole_pinned_block_has_a_hard_ceiling() -> None:
    assert chat_pinned.MAX_PINNED * librarian.PINNED_NOTE_CHARS <= 1_500


def test_an_old_database_without_the_column_upgrades_to_false(tmp_path) -> None:
    """The upgrade path: a notebook made before the column existed gains it, false on every existing note."""
    import sqlite3

    from alembic import command

    from tessellate.core.database_manager import DatabaseManager, _ensure_alembic_baseline
    from tests.test_alembic_full_chain import _columns, _config

    db = tmp_path / "app.db"
    DatabaseManager(db)
    _ensure_alembic_baseline(db)
    command.downgrade(_config(db), "f6d9b2c4a8e1")
    assert "pinned_context" not in _columns(db)["entries"]
    with sqlite3.connect(db) as con:
        values = {"content": "old note", "created_at": "2026-01-01 00:00:00", "updated_at": "2026-01-01 00:00:00"}
        for _, name, kind, notnull, default, _pk in con.execute("PRAGMA table_info(entries)").fetchall():
            if notnull and default is None and name not in values and name != "id":
                values[name] = 0 if "INT" in kind.upper() or "BOOL" in kind.upper() or "FLOAT" in kind.upper() else ""
        con.execute(f"INSERT INTO entries ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})", list(values.values()))
    command.upgrade(_config(db), "head")
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT pinned_context FROM entries WHERE content = 'old note'").fetchall() == [(0,)]


def test_a_pinned_note_rides_a_conversational_message_too() -> None:
    """L-chat-1462: a message that is not about the notebook still carries the pinned notes, clipped."""
    pinned = [{"id": 7, "content": "my allergies: penicillin " + "x" * 5000, "pinned": True, "category": "General"}]
    messages = librarian.build_conversational_messages("hello there", "smalltalk", pinned=pinned)
    system = messages[0]["content"]
    assert "penicillin" in system and "pinned" in system.lower()
    assert len(system) < len(librarian.build_conversational_messages("hello there", "smalltalk")[0]["content"]) + 1_200
    assert "penicillin" not in librarian.build_conversational_messages("hello there", "smalltalk")[0]["content"]


def test_the_conversational_turn_reads_the_pinned_notes(client, session):
    pinned = _made(client, "my allergies: penicillin and shellfish")
    _pin(client, pinned)
    assert [n["id"] for n in chat_pinned.notes_for_prompt(session)] == [pinned]
