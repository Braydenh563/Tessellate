"""The whiteboard and uploads repositories' writes, against a real session (L-world-class-907).

The routes are held unchanged by `test_board_history.py`, `test_media_api.py`
and `test_undo_bin.py`; these hold the verbs they moved behind: each flushes
or adds, and none commits.
"""

from __future__ import annotations

from tessellate.core import undo_bin
from tessellate.core.database import Attachment, Entry, MediaUpload, WhiteboardObject
from tessellate.repo import uploads, whiteboard


def _board(session) -> Entry:
    board = Entry(content="# B", is_board=True)
    session.add(board)
    session.flush()
    return board


def test_whiteboard_add_row_flushes_for_an_id_and_delete_row_removes_it(session):
    board = _board(session)
    row = whiteboard.add_row(session, WhiteboardObject(board_id=board.id, kind="text", data="{}", x=0, y=0, z=1))
    assert row.id is not None
    whiteboard.delete_row(session, row)
    session.flush()
    assert whiteboard.objects_of_kinds(session, board.id, ("text",)) == []
    assert whiteboard.entry(session, board.id) is board


def test_whiteboard_writes_leave_the_commit_to_the_caller(session):
    board = _board(session)
    session.commit()
    row = whiteboard.add_row(session, WhiteboardObject(board_id=board.id, kind="text", data="{}", x=0, y=0, z=1))
    row_id = row.id
    session.rollback()
    assert session.get(WhiteboardObject, row_id) is None, "the repository must not have committed"


def test_create_upload_stores_the_names_size_and_board_only_flag(session):
    upload = uploads.create_upload(session, "a1.png", "photo.png", 123, True)
    session.flush()
    assert upload.id is not None
    assert (upload.filename, upload.original_name, upload.size_bytes, upload.board_only) == ("a1.png", "photo.png", 123, True)
    assert uploads.by_filename(session, "a1.png") is upload


def test_delete_then_restore_upload_keeps_its_id_while_it_is_free(session):
    upload = uploads.create_upload(session, "b.png", "b.png", 5, False)
    session.flush()
    row, upload_id = undo_bin.row_dict(upload), upload.id
    uploads.delete_upload(session, upload)
    session.flush()
    assert uploads.get(session, upload_id) is None
    back = uploads.restore_upload(session, row)
    assert back.id == upload_id and back.filename == "b.png"
    taken = undo_bin.row_dict(back)
    other = uploads.restore_upload(session, taken)
    assert other.id != upload_id, "a taken id gets a fresh one"
    assert session.query(MediaUpload).count() == 2


def test_restore_attachment_and_the_existence_probe(session):
    note = Entry(content="n")
    session.add(note)
    session.flush()
    attachment = Attachment(entry_id=note.id, filename="f.txt", stored_name="s1.txt", mime="text/plain", size=1)
    session.add(attachment)
    session.flush()
    row = undo_bin.row_dict(attachment)
    assert uploads.attachment_exists(session, attachment.id) is True
    session.delete(attachment)
    session.flush()
    assert uploads.attachment_exists(session, row["id"]) is False
    uploads.restore_attachment(session, row)
    session.flush()
    assert uploads.attachment_exists(session, row["id"]) is True
    assert uploads.note_of(session, note.id) is note and uploads.note_of(session, 10**6) is None


def test_object_by_id_finds_a_board_object_or_none(session):
    board = _board(session)
    row = whiteboard.add_row(session, WhiteboardObject(board_id=board.id, kind="topic", data="{}", x=0, y=0, z=1))
    assert whiteboard.object_by_id(session, row.id) is row
    assert whiteboard.object_by_id(session, row.id + 999) is None


def test_add_row_takes_a_new_board_note_and_entry_finds_it(session):
    board = whiteboard.add_row(session, Entry(content="# Map", is_board=True))
    assert board.id is not None
    assert whiteboard.entry(session, board.id) is board
    assert whiteboard.entry(session, board.id + 999) is None
