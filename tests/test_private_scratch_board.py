"""A private space's items on its scratch board have no board note to be sealed with: they were stored, and logged,
readable (found by the security read of 2026-12-27, L-general-6552). Also what a resent held change is told while a
private space is shut."""

from __future__ import annotations

import json
import re

from sqlalchemy import select

from tessellate.core import crypto, deps, vault
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import manager_private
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


def test_words_deleted_before_a_space_was_private_are_sealed_in_the_log(signed_in) -> None:  # noqa: F811
    """The log kept the saved state of what was deleted off the scratch board, and only what still lies there was sealed."""
    client = signed_in
    space, other = _space(client, private=False), _in(client, "default")
    there = _in(client, space)
    box = client.post("/whiteboard/objects", json=_box(WORDS), headers=there).json()
    client.delete(f"/whiteboard/objects/{box['id']}", headers=there)
    many = client.post("/whiteboard/objects", json=_box(WORDS + "2"), headers=there).json()
    client.post("/whiteboard/items/delete-many", json={"objects": [many["id"]]}, headers=there)
    elsewhere = client.post("/whiteboard/objects", json=_box("HERONWORDS"), headers=other).json()
    client.delete(f"/whiteboard/objects/{elsewhere['id']}", headers=other)
    assert _unlock(client).status_code == 200
    for private in (True, False):
        answer = client.put(f"/spaces/{space}/private", json={"private": private, "keep_private": False})
        assert answer.status_code == 200, answer.text
        _unlock(client)
        assert (WORDS in _db_text()) is not private
        assert "HERONWORDS" in _db_text(), "another space's log was sealed too"


def test_a_line_from_before_the_log_named_its_space_is_sealed_in_doubt_and_opened_again(signed_in) -> None:  # noqa: F811
    client = signed_in
    space = _space(client, private=False)
    there = _in(client, space)
    box = client.post("/whiteboard/objects", json=_box(WORDS), headers=there).json()
    client.delete(f"/whiteboard/objects/{box['id']}", headers=there)
    with deps.get_db().session() as session:
        for line in session.query(AuditLog).filter(AuditLog.entity_type == "whiteboard_object"):
            line.payload = json.loads(json.dumps(line.payload).replace(f', "workspace_id": "{space}"', ""))
        session.commit()
    assert _unlock(client).status_code == 200
    for private in (True, False):
        answer = client.put(f"/spaces/{space}/private", json={"private": private, "keep_private": False})
        assert answer.status_code == 200, answer.text
        _unlock(client)
        assert (WORDS in _db_text()) is not private


def test_a_branch_deleted_and_a_tidy_are_sealed_with_their_map_and_follow_a_new_key(signed_in) -> None:  # noqa: F811
    """A branch's delete lists every topic it took, and a Tidy its befores and afters: only the top one was sealed."""
    client = signed_in
    space = _space(client, private=False)
    there = _in(client, space)
    board = client.post("/whiteboard/boards", json={"name": "Plan", "type": "map"}, headers=there).json()["id"]
    top = client.post(f"/whiteboard/boards/{board}/nodes", json={"kind": "topic", "text": "trunk"}, headers=there).json()
    client.post(f"/whiteboard/boards/{board}/nodes", json={"kind": "topic", "text": WORDS, "parent_id": top["id"]}, headers=there)
    nodes = [o["id"] for o in client.get("/whiteboard/", params={"board_id": board}, headers=there).json()["objects"]]
    tidied = client.put(f"/whiteboard/boards/{board}/nodes/move-many", json={"moves": [{"id": i, "x": 5, "y": 5 * i} for i in nodes]}, headers=there)
    gone = client.delete(f"/whiteboard/objects/{top['id']}", headers=there)
    assert tidied.status_code == gone.status_code == 200 and len(gone.json()["deleted"]) == 2, (tidied.text, gone.text)
    assert _unlock(client).status_code == 200
    made = client.put(f"/spaces/{space}/private", json={"private": True})
    assert made.status_code == 200
    assert WORDS not in _db_text()
    _unlock(client)
    old, new = None, crypto.new_dek()
    with vault.request_scope(client.headers["X-Auth-Token"]), deps.get_db().session() as session:
        old = vault.key()
        manager_private.rekey_private_extras(session, old, new)
        held = json.dumps([line.payload for line in session.query(AuditLog).filter(AuditLog.entity_type == "whiteboard_object")])
        session.rollback()
    sealed = set(re.findall(re.escape(crypto.PREFIX) + r'[^"]+', held))
    assert sealed and all(crypto.decrypt(new, one) for one in sealed)


def test_a_resend_about_something_gone_for_good_is_told_so_with_a_private_space_shut(signed_in) -> None:  # noqa: F811
    """A topic under a deleted one and a card of a deleted note were told to wait for an unlock that could not help."""
    client = signed_in
    there = _in(client, _space(client))
    assert _unlock(client).status_code == 200
    hidden = client.post("/entries", json={"content": "behind the lock"}, headers=there).json()["id"]
    home = _in(client, "default")
    board = client.post("/whiteboard/boards", json={"name": "Plan", "type": "map"}, headers=home).json()["id"]
    binned = client.post("/entries", json={"content": "in the bin"}, headers=home).json()["id"]
    client.delete(f"/entries/{binned}", headers=home)
    client.post("/private-spaces/lock")
    resent = {**home, "X-Held-For": "50"}
    nodes = f"/whiteboard/boards/{board}/nodes"
    for path, body, status in (
        (nodes, {"kind": "topic", "text": "leaf", "parent_id": 77777}, 404),
        (nodes, {"kind": "document", "text": "", "ref_id": 77777}, 404),
        ("/whiteboard/nodes", {"entry_id": 77777, "x": 0, "y": 0}, 404),
        ("/whiteboard/nodes", {"entry_id": binned, "x": 0, "y": 0}, 409),
        ("/whiteboard/nodes", {"entry_id": hidden, "x": 0, "y": 0}, 423),
    ):
        told = client.post(path, json=body, headers=resent)
        assert told.status_code == status, (path, body, told.text)
