"""A private space's items on its scratch board have no board note to be sealed with: they were stored, and logged,
readable (found by the security read of 2026-12-27, L-general-6552). Also what a resent held change is told while a
private space is shut."""

from __future__ import annotations

from tests.test_private_spaces import _db_text, _in, _space, _unlock, signed_in  # noqa: F401, F811  (the fixture)

WORDS = "OSPREYWORDS"


def _box(words: str, board_id: int | None = None) -> dict:
    return {"kind": "text", "data": {"content": words}, "board_id": board_id, "x": 1, "y": 1, "width": 160, "height": 60}


def _sketch(words: str) -> dict:
    return {"data": '{"type":"text","content":"%s"}' % words, "x": 0, "y": 0}


def test_a_scratch_board_item_of_a_private_space_is_ciphertext_in_the_row_and_the_log(signed_in) -> None:  # noqa: F811
    client = signed_in
    space = _space(client)
    assert _unlock(client).status_code == 200
    box = client.post("/whiteboard/objects", json=_box(WORDS), headers=_in(client, space))
    assert box.status_code == 201, box.text
    assert box.json()["workspace_id"] == space
    drawn = client.post("/whiteboard/sketches", json=_sketch(WORDS), headers=_in(client, space))
    assert drawn.status_code == 200, drawn.text
    assert WORDS not in _db_text()
    #: Edited from All, as the board there does: still sealed, row and log.
    for where in (space, "all"):
        saved = client.put(f"/whiteboard/objects/{box.json()['id']}", json=_box(WORDS + " again"), headers=_in(client, where))
        assert saved.status_code == 200, saved.text
        assert WORDS not in _db_text(), where
    #: A card's thread, which the log keeps too.
    note = client.post("/entries", json={"content": "a card"}, headers=_in(client, space)).json()
    card = client.post("/whiteboard/nodes", json={"entry_id": note["id"], "x": 0, "y": 0, "comments": [{"id": "c1", "text": WORDS, "at": "2026-01-01T00:00:00Z"}]}, headers=_in(client, space))
    assert card.status_code == 200, card.text
    assert WORDS not in _db_text()


def test_a_space_made_private_seals_what_was_already_on_its_scratch_board(signed_in) -> None:  # noqa: F811
    client = signed_in
    space = _space(client, private=False)
    box = client.post("/whiteboard/objects", json=_box(WORDS), headers=_in(client, space))
    assert box.status_code == 201, box.text
    assert WORDS in _db_text()
    assert _unlock(client).status_code == 200
    made = client.put(f"/spaces/{space}/private", json={"private": True})
    assert made.status_code == 200, made.text
    assert WORDS not in _db_text()
    assert _unlock(client).status_code == 200
    state = client.get("/whiteboard/", headers=_in(client, space)).json()
    assert [o["data"]["content"] for o in state["objects"]] == [WORDS]


def test_a_resent_change_is_never_told_not_found_while_a_private_space_is_shut(signed_in) -> None:  # noqa: F811
    client = signed_in
    space = _space(client)
    assert _unlock(client).status_code == 200
    box = client.post("/whiteboard/objects", json=_box(WORDS), headers=_in(client, space)).json()
    shut = client.post("/private-spaces/lock")
    assert shut.status_code == 200
    url = f"/whiteboard/objects/{box['id']}"
    resent = {**_in(client, "all"), "X-Held-For": "50"}
    told = client.put(url, json=_box("changed"), headers=resent)
    assert told.status_code == 423, told.text
    assert told.json()["code"] == "private_space_locked"
    gone = client.delete(url, headers=resent)
    assert gone.status_code == 423
    #: A request that is not a resend is told what it was before; so is a resend with every space open.
    fresh = client.put(url, json=_box("changed"), headers=_in(client, "all"))
    assert fresh.status_code == 404
    assert _unlock(client).status_code == 200
    missing = client.put("/whiteboard/objects/999999", json=_box("x"), headers=resent)
    assert missing.status_code == 404
