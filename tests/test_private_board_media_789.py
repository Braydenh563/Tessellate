"""L-general-789: a picture on a private board or map is sealed like one in a private note.

A board's pictures are not in its text: a whiteboard object's `data` names a
`/media` upload, and the board's background does too (`entries.board_settings`).
L-general-784 sealed an upload by the private notes' text only, so these stayed
in clear in `media/` and in the caption. Each test plants a canary in the
picture's bytes and caption and scans `media/` and the database for it.
"""

from __future__ import annotations

import pytest

from tessellate.core import deps, vault
from tests.test_private_note_media_784 import (  # noqa: F401
    CANARY, _assert_plain, _assert_sealed, _note, _privacy, _raw, _sealed, _upload, signed_in,
)


def _board(client, name: str = "Plan") -> int:
    made = client.post("/whiteboard/boards", json={"name": name})
    assert made.status_code == 201, made.text
    return made.json()["id"]


def _picture(client, board_id: int, name: str) -> int:
    made = client.post(
        "/whiteboard/objects",
        json={"board_id": board_id, "kind": "image", "x": 0, "y": 0, "width": 40, "height": 40, "data": {"url": f"/media/{name}"}},
    )
    assert made.status_code == 201, made.text
    return made.json()["id"]


def _background(client, board_id: int, image: str | None) -> None:
    done = client.put(f"/whiteboard/boards/{board_id}", json={"background": {"image": image}})
    assert done.status_code == 200, done.text


def test_a_board_made_private_seals_its_picture_and_made_ordinary_opens_it(signed_in):  # noqa: F811
    client = signed_in
    upload_id, name = _upload(client)
    board = _board(client)
    _picture(client, board, f"{name}")
    _assert_plain(upload_id, name)

    _privacy(client, board, True)
    _assert_sealed(client, upload_id, name)

    _privacy(client, board, False)
    _assert_plain(upload_id, name)


def test_a_picture_added_to_a_private_board_lands_sealed_and_deleted_it_is_released(signed_in):  # noqa: F811
    client = signed_in
    board = _board(client)
    _privacy(client, board, True)
    upload_id, name = _upload(client)
    _assert_plain(upload_id, name)
    object_id = _picture(client, board, name)
    _assert_sealed(client, upload_id, name)

    gone = client.delete(f"/whiteboard/objects/{object_id}")
    assert gone.status_code in (200, 204), gone.text
    _assert_plain(upload_id, name)


def test_a_picture_moved_off_a_private_board_object_is_released(signed_in):  # noqa: F811
    client = signed_in
    board = _board(client)
    _privacy(client, board, True)
    first, name = _upload(client)
    object_id = _picture(client, board, name)
    assert _sealed(name)
    second, other = _upload(client)
    edited = client.put(
        f"/whiteboard/objects/{object_id}",
        json={"board_id": board, "kind": "image", "x": 0, "y": 0, "width": 40, "height": 40, "data": {"url": f"/media/{other}"}},
    )
    assert edited.status_code == 200, edited.text
    assert _sealed(other) and not _sealed(name)
    assert first != second


def test_a_private_boards_background_picture_is_sealed_and_cleared_is_released(signed_in):  # noqa: F811
    client = signed_in
    upload_id, name = _upload(client)
    board = _board(client)
    _background(client, board, f"/media/{name}")
    _assert_plain(upload_id, name)

    _privacy(client, board, True)
    _assert_sealed(client, upload_id, name)

    _background(client, board, None)
    _assert_plain(upload_id, name)


def test_a_background_set_on_a_private_map_lands_sealed(signed_in):  # noqa: F811
    client = signed_in
    board = _board(client)
    _privacy(client, board, True)
    upload_id, name = _upload(client)
    _background(client, board, f"/media/{name}")
    _assert_sealed(client, upload_id, name)


def test_a_picture_shared_with_a_readable_note_is_sealed_while_a_private_board_has_it(signed_in):  # noqa: F811
    client = signed_in
    upload_id, name = _upload(client)
    _note(client, name, private=False)
    board = _board(client)
    _picture(client, board, name)
    _assert_plain(upload_id, name)
    _privacy(client, board, True)
    _assert_sealed(client, upload_id, name)  # L-general-790: the readable note's copy is sealed too
    _privacy(client, board, False)
    _assert_plain(upload_id, name)


def test_a_picture_stays_sealed_while_a_private_note_or_another_private_board_has_it(signed_in):  # noqa: F811
    client = signed_in
    upload_id, name = _upload(client)
    first, second = _board(client, "A"), _board(client, "B")
    _picture(client, first, name)
    _picture(client, second, name)
    note = _note(client, name, private=True)
    _privacy(client, first, True)
    _privacy(client, second, True)
    _assert_sealed(client, upload_id, name)
    _privacy(client, first, False)
    _assert_sealed(client, upload_id, name)
    _privacy(client, second, False)
    _assert_sealed(client, upload_id, name)  # the private note still embeds it
    _privacy(client, note, False)
    _assert_plain(upload_id, name)


def test_a_purged_private_board_releases_its_picture(signed_in):  # noqa: F811
    client = signed_in
    upload_id, name = _upload(client)
    board = _board(client)
    _picture(client, board, name)
    _privacy(client, board, True)
    assert _sealed(name)
    binned = client.delete(f"/entries/{board}")
    assert binned.status_code == 200
    assert _sealed(name), "a binned board keeps its picture sealed: the bin restores it"
    purged = client.delete(f"/entries/{board}/purge")
    assert purged.status_code == 200, purged.text
    _assert_plain(upload_id, name)


def test_a_locked_vault_refuses_a_private_boards_picture(signed_in):  # noqa: F811
    client = signed_in
    _upload_id, name = _upload(client)
    board = _board(client)
    _picture(client, board, name)
    _privacy(client, board, True)
    client.post("/auth/lock")
    vault.close()
    reply = client.get(f"/media/{name}")
    assert reply.status_code in (401, 409, 423)
    assert CANARY not in reply.content


def test_the_sweep_flags_and_seals_a_private_boards_picture_an_older_version_left_plain(signed_in):  # noqa: F811
    """Existing data: a board made private before this version left its picture unflagged and plain."""
    import sqlite3

    from tessellate.core import sealed_files
    from tessellate.entry import private_files

    client = signed_in
    upload_id, name = _upload(client)
    board = _board(client)
    _picture(client, board, name)
    _privacy(client, board, True)
    path = deps.get_config().data_dir / "media" / name
    with vault.request_scope(client.token):
        sealed_files.unseal(path)
    conn = sqlite3.connect(deps.get_config().db_path)
    conn.execute(
        "UPDATE media_uploads SET caption = ?, in_private_note = 0 WHERE id = ?", ("Caption " + CANARY.decode(), upload_id)
    )
    conn.commit()
    conn.close()
    assert _media_unsealed(name)

    with vault.request_scope(client.token):
        assert private_files.seal_legacy() == 1
        assert private_files.seal_legacy() == 0
    _assert_sealed(client, upload_id, name)
    assert _raw(upload_id)[2]


def _media_unsealed(name: str) -> bool:
    return not _sealed(name)


@pytest.mark.parametrize("private", [True, False])
def test_an_ordinary_boards_picture_is_never_sealed_by_a_board(signed_in, private):  # noqa: F811
    client = signed_in
    upload_id, name = _upload(client)
    board = _board(client)
    _picture(client, board, name)
    _background(client, board, f"/media/{name}")
    if private:
        _privacy(client, board, True)
        _privacy(client, board, False)
    _assert_plain(upload_id, name)


def test_a_release_that_could_not_read_the_notes_is_finished_by_the_next_sweep(signed_in, monkeypatch):  # noqa: F811
    """The vault locked as a picture left its board: the flag stays, and the sweep that has the key clears it."""
    from tessellate.entry import private_files

    client = signed_in
    board = _board(client)
    _privacy(client, board, True)
    upload_id, name = _upload(client)
    object_id = _picture(client, board, name)
    assert _sealed(name)

    with monkeypatch.context() as patched:
        patched.setattr(private_files, "_privately_embedded", lambda session, skip: None)
        gone = client.delete(f"/whiteboard/objects/{object_id}")
        assert gone.status_code in (200, 204), gone.text
    assert _sealed(name) and _raw(upload_id)[2], "a release that cannot read the notes leaves the picture sealed"

    with vault.request_scope(client.token):
        assert private_files.seal_legacy() == 1
        assert private_files.seal_legacy() == 0
    _assert_plain(upload_id, name)


def test_editing_many_objects_on_a_private_board_looks_the_board_up_once(signed_in):  # noqa: F811
    """The flush hook asked the table whether the board was private once per object (N+1)."""
    import sqlalchemy as sa

    from tessellate.core.database import WhiteboardObject

    client = signed_in
    board = _board(client)
    _privacy(client, board, True)
    _upload_id, name = _upload(client)
    for _ in range(12):
        _picture(client, board, name)
    db = deps.get_db()
    seen: list[str] = []

    def count(conn, cursor, statement, *rest):  # noqa: ANN001, ANN202
        seen.append(statement)

    with vault.request_scope(client.token), db.session() as session:
        rows = list(session.scalars(sa.select(WhiteboardObject).where(WhiteboardObject.board_id == board)))
        for row in rows:
            row.x = 5
        sa.event.listen(db.engine, "before_cursor_execute", count)
        try:
            session.commit()
        finally:
            sa.event.remove(db.engine, "before_cursor_execute", count)
    #: Two one-column reads: `note_private`'s and the seal's (`database._sealed_owner_private`, once per board per
    #: flush, L-general-795: it was a full row per object, 12 more).
    reads = [q for q in seen if "FROM entries" in q]
    assert len(reads) <= 2 and all(q.startswith("SELECT entries.is_private") for q in reads), reads
