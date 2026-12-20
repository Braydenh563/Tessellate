"""L-general-789 review: a board written by a sync pull keeps its pictures' seal right.

`Apply._write_board` replaces a board's rows with bulk deletes (no flush hook sees
them) and may flip its privacy while leaving its settings alone.
"""

from __future__ import annotations

import json

from sqlalchemy import select

from tessellate.core import deps, vault
from tessellate.core.database import Entry
from tessellate.entry import sync_extras
from tessellate.entry.sync_extras_apply import Apply
from tests.test_private_board_media_789 import _background, _board, _picture  # noqa: F401
from tests.test_private_note_media_784 import _assert_plain, _assert_sealed, _privacy, _upload, signed_in  # noqa: F401


def _arrive(client, board_id: int, *, private: bool, settings: str | None) -> None:
    """The other computer's copy of the board, with no objects, written over this one."""
    item = {"is_private": private, "is_deleted": False, "board_settings": settings, "updated_at": "2026-11-01T12:00:00"}
    empty = {key: [] for key, _ in sync_extras.CANVAS}
    with vault.request_scope(client.token), deps.get_db().session() as session:
        board = session.scalars(select(Entry).where(Entry.id == board_id)).one()
        content = board.content
        Apply(session, deps.get_config().data_dir, "me", "peer", None)._write_board(board, item, empty, content, settings)  # noqa: SLF001
        session.commit()


def test_a_board_replaced_by_a_pull_releases_the_pictures_it_no_longer_has(signed_in):  # noqa: F811
    client = signed_in
    upload_id, name = _upload(client)
    board = _board(client)
    _picture(client, board, name)
    _privacy(client, board, True)
    _assert_sealed(client, upload_id, name)

    _arrive(client, board, private=True, settings=None)
    _assert_plain(upload_id, name)


def test_a_board_made_private_by_a_pull_seals_its_unchanged_background(signed_in):  # noqa: F811
    client = signed_in
    upload_id, name = _upload(client)
    board = _board(client)
    _background(client, board, f"/media/{name}")
    with deps.get_db().session() as session:
        settings = session.get(Entry, board).board_settings
    assert json.loads(settings)["background"]["image"] == f"/media/{name}"
    _assert_plain(upload_id, name)

    _arrive(client, board, private=True, settings=settings)
    _assert_sealed(client, upload_id, name)

    _arrive(client, board, private=False, settings=settings)
    _assert_plain(upload_id, name)
