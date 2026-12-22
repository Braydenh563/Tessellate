"""What a sync leaves behind is said (audit c3, 2026-12-22): three recordings on one computer are none on the other,
and nothing on the sheet, the last-synced line or the help mentioned it. Counts only: no title, so a locked private
space gives nothing away. Times are the suite's fixed one."""

from __future__ import annotations

from tessellate.core import crypto, deps, sync_state, vault
from tessellate.core.database import Attachment, Contact, Entry, MediaUpload, Recording
from tessellate.entry import sync_left
from tests._clock import SUITE_NOW

PHRASE = "correct horse battery"


def _fill(session) -> None:
    session.add_all([Recording(filename="talk.webm") for _ in range(3)])
    session.add(Contact(name="Sam"))
    session.add(Entry(content="gAAAAAsealed", is_private=True))
    session.commit()


def test_the_words_name_what_stayed_and_why(session):
    _fill(session)
    assert sync_left.said(session, "folder") == (
        "Stayed on this computer: 1 private item (never put in a folder), 3 recordings and 1 contact.")
    assert sync_left.said(session, "network") == "Stayed on this computer: 3 recordings and 1 contact."


def test_the_librarys_pictures_are_counted(session):
    """A note's picture is a Library file the sync does not send, so the note arrived without it and nothing said so."""
    session.add(MediaUpload(filename="fern.png", original_name="fern.png"))
    session.commit()
    assert sync_left.said(session, "network") == "Stayed on this computer: 1 Library file."


def test_nothing_left_is_no_words_and_the_bin_is_not_counted(session):
    assert sync_left.said(session, "folder") == ""
    _fill(session)
    for row in [*session.query(Recording), *session.query(Contact), *session.query(Entry)]:
        if hasattr(row, "is_deleted"):
            row.is_deleted = True
        if hasattr(row, "deleted_at"):
            row.deleted_at = SUITE_NOW
    session.commit()
    said = sync_left.said(session, "folder")
    assert "private item" not in said and "recording" not in said


def test_a_private_notes_file_is_counted_never_named(session):
    vault.set_key(crypto.new_dek())
    note = Entry(content="gAAAAAsealed", is_private=True)
    session.add(note)
    session.flush()
    session.add(Attachment(entry_id=note.id, filename="biopsy.png", stored_name="x.bin"))
    session.commit()
    vault.close()
    assert sync_left.said(session, "network") == "Stayed on this computer: 1 file on a private note."


def test_both_ways_in_say_it_and_a_computer_that_never_synced_does_not(client, tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    with deps.get_db().session() as session:
        _fill(session)
    assert client.get("/sync/status").json()["left"] == ""
    folder = tmp_path / "shared"
    folder.mkdir()
    done = client.post("/sync/folder", json={"folder": str(folder), "passphrase": PHRASE}).json()
    assert "3 recordings" in done["left"] and "1 private item (never put in a folder)" in done["left"]
    data_dir = deps.get_config().data_dir
    sync_state.save_peer(data_dir, "feedfacecafe", cursor=1, synced_at=1.0, error="", via="network", last={"waiting": 2})
    line = client.get("/sync/status").json()
    assert line["left"] == (
        "2 changes to private items wait: pair again with both notebooks unlocked. "
        "Stayed on this computer: 3 recordings and 1 contact.")


def test_waiting_changes_are_said_with_what_to_do():
    assert sync_left.held(0, "folder", False) == ""
    assert sync_left.held(1, "folder", False) == "1 change to a private item waits: unlock private notes, then sync again."
    assert sync_left.held(2, "network", True) == "2 changes to private items wait: unlock private notes, then sync again."
