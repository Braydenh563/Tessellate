"""L-general-451: a library upload's file name made inside a private space
was left in clear in `media_uploads.original_name`. The board title the
audit also named is sealed at create and rename; this pins both."""

from __future__ import annotations

import pytest

from tests.test_private_spaces_round2 import _db_text, _in, _lock, _signed_in, _space, _unlock

from tessellate.core import spacelock

WORD = "boathouse"


@pytest.fixture()
def signed_in(client):
    yield _signed_in(client)
    spacelock.close_all()


def test_a_private_space_board_title_and_upload_name_leave_no_word_in_the_file(signed_in):
    client = signed_in
    space = _space(client)
    _unlock(client)
    board = client.post("/whiteboard/boards", json={"name": f"{WORD} plans", "type": "board"}, headers=_in(space))
    assert board.status_code in (200, 201), board.text
    renamed = client.put(f"/whiteboard/boards/{board.json()['id']}", json={"name": f"{WORD} renamed"}, headers=_in(space))
    assert renamed.status_code == 200, renamed.text
    up = client.post("/media/upload", files={"file": (f"{WORD}.png", b"\x89PNG\r\n\x1a\n", "image/png")}, data={"direct": "false"}, headers=_in(space))
    assert up.status_code == 200, up.text
    _lock(client)
    stored = _db_text()
    assert WORD not in stored

