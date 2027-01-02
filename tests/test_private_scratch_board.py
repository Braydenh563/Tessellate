"""A private space's items on its scratch board have no board note to be sealed with: they were stored, and logged,
readable (found by the security read of 2026-12-27, L-general-6552). Also what a resent held change is told while a
private space is shut."""

from __future__ import annotations

import json

from sqlalchemy import select

from tessellate.core import crypto, deps, vault
from tessellate.core.database_models_more import AuditLog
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


def test_a_resent_change_of_a_deleted_item_is_told_so_with_a_private_space_shut(signed_in) -> None:  # noqa: F811
    """It was told to wait for the unlock, and waited for ever."""
    client = signed_in
    space = _space(client)
    assert _unlock(client).status_code == 200
    kept = client.post("/whiteboard/objects", json={**_box(WORDS), "client_key": "wb-shut"}, headers=_in(client, space)).json()
    box = client.post("/whiteboard/objects", json=_box("plain"), headers=_in(client, "default")).json()
    answer = client.delete(f"/whiteboard/objects/{box['id']}", headers=_in(client, "default"))
    assert answer.status_code == 200
    answer = client.post("/private-spaces/lock")
    assert answer.status_code == 200
    resent = {**_in(client, "all"), "X-Held-For": "50"}
    answer = client.put(f"/whiteboard/objects/{box['id']}", json=_box("x"), headers=resent)
    assert answer.status_code == 404
    answer = client.delete("/whiteboard/made/object/wb-none", headers=resent)
    assert answer.status_code == 404
    on_no_board = client.post("/whiteboard/objects", json={**_box("x"), "board_id": 999999}, headers=resent)
    assert on_no_board.status_code == 404, on_no_board.text
    #: One the shut space does hold still waits.
    answer = client.put(f"/whiteboard/objects/{kept['id']}", json=_box("x"), headers=resent)
    assert answer.status_code == 423
    answer = client.delete("/whiteboard/made/object/wb-shut", headers=resent)
    assert answer.status_code == 423


def test_a_scratch_items_history_outlives_an_unlock_and_is_sealed(signed_in) -> None:  # noqa: F811
    """Each unlock seals the space again, and cleared every saved state of its board's items."""
    client = signed_in
    space = _space(client, private=False)
    box = client.post("/whiteboard/objects", json=_box(WORDS), headers=_in(client, space)).json()
    client.put(f"/whiteboard/objects/{box['id']}", json=_box(WORDS + " again"), headers=_in(client, space))
    assert _unlock(client).status_code == 200
    answer = client.put(f"/spaces/{space}/private", json={"private": True})
    assert answer.status_code == 200
    client.post("/private-spaces/lock")
    assert _unlock(client).status_code == 200
    assert WORDS not in _db_text()
    session = deps.get_db().session()
    try:
        lines = session.scalars(select(AuditLog).where(AuditLog.entity_type == "whiteboard_object", AuditLog.entity_id == box["id"]).order_by(AuditLog.id)).all()
        states = [line.payload["after"] for line in lines]
    finally:
        session.close()
    assert len(states) == 2 and all(state["x"] == 1 for state in states), states
    assert [WORDS in crypto.decrypt(vault._dek, state["data"]) for state in states] == [True, True]


def _in_the_table(table: str) -> list[str]:
    session = deps.get_db().session()
    try:
        return [row[0] for row in session.connection().exec_driver_sql(f"select data from {table}")]
    finally:
        session.close()


def test_history_from_before_a_space_was_private_reads_and_restores_while_it_is_and_after(signed_in) -> None:  # noqa: F811
    """The saved states were sealed and never opened: the preview left the boxes out, and once the space was an ordinary
    one again, Restore wrote ciphertext into the board's own rows."""
    client = signed_in
    space = _space(client, private=False)
    there = _in(client, space)
    box, other = (client.post("/whiteboard/objects", json=_box(words), headers=there).json() for words in (WORDS, "other end"))
    link = {"type": "link-arrow", "sourceId": box["id"], "sourceKind": "object", "targetId": other["id"], "targetKind": "object"}
    client.post("/whiteboard/sketches", json={"data": json.dumps(link), "x": 0, "y": 0}, headers=there)
    moment = client.get("/whiteboard/history", headers=there).json()["moments"][0]["id"]
    assert _unlock(client).status_code == 200
    for private in (True, False):
        answer = client.put(f"/spaces/{space}/private", json={"private": private})
        assert answer.status_code == 200
        _unlock(client)
        shown = client.get(f"/whiteboard/history/{moment}", headers=there).json()
        assert WORDS in [o["data"]["content"] for o in shown["objects"]], (private, shown)
        assert [json.loads(s["data"])["type"] for s in shown["sketches"]] == ["link-arrow"], (private, shown)
        for one in client.get("/whiteboard/", headers=there).json()["objects"]:
            client.delete(f"/whiteboard/objects/{one['id']}", headers=there)
        put = client.post(f"/whiteboard/history/{moment}/restore", json={}, headers=there)
        assert put.status_code == 200, put.text
        state = client.get("/whiteboard/", headers=there).json()
        ids = {o["data"]["content"]: o["id"] for o in state["objects"]}
        assert set(ids) == {WORDS, "other end"}, (private, state)
        ends = json.loads(state["sketches"][0]["data"])
        assert (ends["sourceId"], ends["targetId"]) == (ids[WORDS], ids["other end"]), private
        assert (WORDS in _db_text()) is not private
        for table in ("whiteboard_objects", "whiteboard_sketches"):
            assert all(crypto.is_encrypted(data) is private for data in _in_the_table(table)), (private, table)
