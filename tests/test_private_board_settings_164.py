"""Source text: the last test reads every source file for a raw reader of the settings column, which no behaviour shows.

L-whiteboard-164: a private board's settings (layer names, background path)
are sealed in the row like its objects, readable when unlocked, plain defaults
when locked, and every reader goes through `private_board`."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from tessellate.core import deps, vault
from tests.test_private_board_media_789 import _board
from tests.test_private_note_media_784 import _privacy, _upload, signed_in  # noqa: F401

LAYER = "SECRETLAYERQ"


def _raw_settings(board_id: int) -> str:
    conn = sqlite3.connect(deps.get_config().db_path)
    try:
        return str(conn.execute("SELECT board_settings FROM entries WHERE id = ?", (board_id,)).fetchone()[0])
    finally:
        conn.close()


def _style(client, board: int, name: str) -> None:
    done = client.put(
        f"/whiteboard/boards/{board}",
        json={"background": {"image": f"/media/{name}"}, "layers": [{"id": "l1", "name": LAYER}]},
    )
    assert done.status_code == 200, done.text


def _listed(client, board: int) -> dict:
    return next(b for b in client.get("/whiteboard/boards").json() if b["id"] == board)


def test_a_private_boards_settings_are_sealed_and_read_back_while_unlocked(signed_in):  # noqa: F811
    client = signed_in
    _upload_id, name = _upload(client)
    board = _board(client)
    _style(client, board, name)
    assert LAYER in _raw_settings(board)

    _privacy(client, board, True)
    raw = _raw_settings(board)
    assert LAYER not in raw and name not in raw
    shown = _listed(client, board)
    assert shown["layers"][0]["name"] == LAYER and name in shown["background"]["image"]

    _style(client, board, name)  # a write while private stays sealed
    assert LAYER not in _raw_settings(board)

    _privacy(client, board, False)
    assert LAYER in _raw_settings(board)
    assert _listed(client, board)["layers"][0]["name"] == LAYER


def test_a_locked_vault_shows_a_private_board_with_default_settings(signed_in):  # noqa: F811
    client = signed_in
    _upload_id, name = _upload(client)
    board = _board(client)
    _style(client, board, name)
    _privacy(client, board, True)
    vault.close()
    shown = _listed(client, board)
    assert shown["layers"] == [] and shown["background"] == {}
    refused = client.put(f"/whiteboard/boards/{board}", json={"layers": [{"id": "l2", "name": "x"}]})
    assert refused.status_code in (409, 423), refused.text
    assert LAYER not in _raw_settings(board)


def test_the_unlock_sweep_seals_a_private_boards_plain_settings(signed_in):  # noqa: F811
    from tessellate.entry import private_board

    client = signed_in
    _upload_id, name = _upload(client)
    board = _board(client)
    _style(client, board, name)
    _privacy(client, board, True)
    conn = sqlite3.connect(deps.get_config().db_path)  # a private board that predates sealing
    conn.execute("UPDATE entries SET board_settings = ? WHERE id = ?", ('{"layers": [{"id": "l1", "name": "%s"}]}' % LAYER, board))
    conn.commit()
    conn.close()
    assert LAYER in _raw_settings(board)
    with vault.request_scope(client.token), deps.get_db().session() as session:
        assert private_board.seal_plain_settings(session) == 1
        session.commit()
        assert private_board.seal_plain_settings(session) == 0
    assert LAYER not in _raw_settings(board)
    assert _listed(client, board)["layers"][0]["name"] == LAYER


#: Files that may name the column: its definition and the accessor.
_ALLOWED = {"core/database.py", "entry/private_board.py"}


def test_no_raw_board_settings_reader_outside_the_accessor():
    src = Path(__file__).resolve().parents[1] / "src" / "tessellate"
    offenders = []
    for path in src.rglob("*.py"):
        rel = path.relative_to(src).as_posix()
        if rel in _ALLOWED or rel == "entry/private_files.py":  # private_files: its own owner (SQL reads)
            continue
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if re.search(r"\.board_settings\b", line) and not line.lstrip().startswith("#"):
                offenders.append(f"{rel}:{number}")
    assert offenders == []


def test_a_private_boards_background_still_counts_as_used_once_sealed(signed_in):  # noqa: F811
    """L-whiteboard-165: `private_files` read the sealed settings as raw text,
    so a private board's background looked unreferenced and could be released
    back to plain."""
    from tessellate.entry import private_files

    client = signed_in
    _upload_id, name = _upload(client)
    board = _board(client)
    _style(client, board, name)
    _privacy(client, board, True)
    with vault.request_scope(client.token), deps.get_db().session() as session:
        assert name in private_files.board_media(session, [board])
        assert name in (private_files._privately_embedded(session, None) or set())
