"""L-general-4760: what a private space files its notes under is sealed in the
database file, as its notes are, and everything that matches or sorts by the
name still works while the space is open."""

from __future__ import annotations

import pytest
from sqlalchemy import func, select

from tests.test_private_spaces_round2 import _db_text, _in, _lock, _signed_in, _space, _unlock

from tessellate.core import deps, spacelock, vault
from tessellate.core.database import Category, NoteGroup

WORD = "boathouse"


@pytest.fixture()
def signed_in(client):
    yield _signed_in(client)
    spacelock.close_all()


def _category(client, space, name, **more) -> int:
    made = client.post("/categories", json={"name": name, **more}, headers=_in(space))
    assert made.status_code in (200, 201), made.text
    return next(c["id"] for c in client.get("/categories", headers=_in(space)).json() if c["name"] == name)


def _stored() -> list[str]:
    """The names as they lie in the file."""
    with deps.get_db().session() as session:
        return list(session.connection().exec_driver_sql("SELECT name FROM categories UNION ALL SELECT name FROM note_groups").scalars())


def _names(client, space) -> list[str]:
    return [c["name"] for c in client.get("/categories", headers=_in(space)).json()]


def _filed(client):
    """A private space with a category, a group and a note in both."""
    space = _space(client)
    _unlock(client)
    headers = _in(space)
    cid = _category(client, space, f"{WORD} plans")
    _category(client, space, "Allotment")
    gid = client.post("/groups", json={"name": f"{WORD} group"}, headers=headers).json()["id"]
    note = client.post("/entries", json={"content": "a line", "category": f"{WORD} plans"}, headers=headers).json()["id"]
    return space, cid, gid, note


def test_the_names_are_not_in_the_file_and_no_route_shows_them_locked(signed_in):
    client = signed_in
    space, cid, gid, _note = _filed(client)
    client.patch(f"/groups/{gid}", json={"name": f"{WORD} crew"}, headers=_in(space))
    client.delete(f"/groups/{gid}", headers=_in(space))
    client.post("/groups", json={"name": f"{WORD} rowers"}, headers=_in(space))
    assert WORD not in _db_text(), "a name, or a log line about it, lies readable"
    _lock(client)
    for headers in ({}, _in("all"), _in("default"), _in(space)):
        for path in ("/categories", "/groups", "/audit"):
            assert WORD not in client.get(path, headers=headers).text


def test_a_sealed_name_is_matched_sorted_and_kept_single(signed_in):
    client = signed_in
    space, cid, gid, note = _filed(client)
    assert _names(client, space)[:1] and set(_names(client, space)) >= {"Allotment", f"{WORD} plans"}
    again = client.post("/entries", json={"content": "two", "category": f"{WORD} plans"}, headers=_in(space)).json()
    reply = client.post("/groups", json={"name": f"{WORD} group"}, headers=_in(space))
    assert reply.status_code == 409
    assert again["id"] != note
    with vault.acting_for(client.headers["X-Auth-Token"]), deps.get_db().session() as session:
        ours = Category.workspace_id == space
        assert session.scalars(select(Category.id).where(ours, Category.name == f"{WORD} plans")).all() == [cid]
        assert session.scalars(select(Category.id).where(ours, func.lower(Category.name).like(f"{WORD}%"))).all() == [cid]
        listed = session.scalars(select(Category.name).where(ours).order_by(Category.name)).all()
        assert listed == sorted(listed) and len(listed) == len(set(listed))
        assert session.scalars(select(NoteGroup.name)).all() == [f"{WORD} group"]


@pytest.mark.parametrize("keep", [True, False])
def test_made_ordinary_and_private_again(signed_in, keep):
    client = signed_in
    space, *_ = _filed(client)
    reply = client.put(f"/spaces/{space}/private", json={"private": False, "keep_private": keep})
    assert reply.status_code == 200
    assert {f"{WORD} plans", f"{WORD} group"} <= set(_stored())
    reply = client.put(f"/spaces/{space}/private", json={"private": True})
    assert reply.status_code == 200
    assert WORD not in _db_text()


def test_a_deleted_space_leaves_names_an_ordinary_space_can_read(signed_in):
    client = signed_in
    space, *_ = _filed(client)
    gone = client.delete(f"/spaces/{space}?move_to=default")
    assert gone.status_code == 200, gone.text
    assert {f"{WORD} plans", f"{WORD} group"} <= set(_stored())
    back = client.post("/spaces/restore", json=gone.json()["restore"])
    assert back.status_code in (200, 201), back.text
    assert f"{WORD} plans" in _names(client, space)
    assert WORD not in _db_text()


def test_a_space_deleted_into_one_with_the_same_group_keeps_both(client):
    """It answered a 500, whatever kind of space it was."""
    other = client.post("/spaces", json={"name": "Other"}).json()["id"]
    note = client.post("/entries", json={"content": "a line"}, headers=_in(other)).json()["id"]
    ids = [client.post("/groups", json={"name": "Trips"}, headers=_in(s)).json()["id"] for s in ("default", other)]
    client.post(f"/groups/{ids[1]}/notes", json={"ids": [note]}, headers=_in(other))
    gone = client.delete(f"/spaces/{other}?move_to=default")
    assert gone.status_code == 200, gone.text
    groups = client.get("/groups", headers=_in("default")).json()
    assert [(g["id"], g["name"], g["count"]) for g in groups] == [(ids[0], "Trips", 0), (ids[1], "Trips (2)", 1)]
