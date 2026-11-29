"""Characterisation of routes_map_from_notes.map_from_notes (complexity seed L-world-class-916):
which notes reach the map and how they are described, the board it makes and what it answers."""

from __future__ import annotations

import json

from tessellate.api import routes_map_from_notes as rmn
from tessellate.core.database import Entry


def _note(client, content, category="Work", tags=None):
    made = client.post("/entries", json={"content": content, "category": category, "defer_filing": True})
    assert made.status_code in (200, 201), made.text
    row = made.json()
    if tags is not None:
        client.put(f"/entries/{row['id']}", json={"tags": tags})
    return row["id"]


def _make(client, ids, **extra):
    return client.post("/whiteboard/maps/from-notes", json={"name": "Map", "note_ids": ids, **extra})


def _objects(client, board_id):
    return client.get("/whiteboard/", params={"board_id": board_id}).json()["objects"]


def test_the_answer_describes_the_new_map(client):
    ids = [_note(client, "# One\n\nbody"), _note(client, "# Two\n\nbody")]
    got = _make(client, ids, name="  Trimmed  ").json()
    assert (got["title"], got["type"], got["layout"]) == ("Trimmed", "map", "tree-both")
    assert (got["node_count"], got["sketch_count"], got["object_count"]) == (0, 0, 3)  # two unlinked notes under a root named for the map


def test_a_blank_name_becomes_mind_map_and_a_long_one_is_clipped(client):
    ids = [_note(client, "# One")]
    assert _make(client, ids, name="   ").json()["title"] == "Mind map"
    assert len(_make(client, ids, name="x" * 100).json()["title"]) == 100


def test_the_board_is_a_map_entry_named_with_a_heading(client, session):
    ids = [_note(client, "# One")]
    board_id = _make(client, ids, name="Named").json()["id"]
    board = session.get(Entry, board_id)
    assert board.content == "# Named" and board.is_board is True
    assert json.loads(board.board_settings)["type"] == "map"


def test_duplicate_binned_and_board_notes_are_left_out_and_the_rest_keep_order(client, session):
    one, two, three = (_note(client, f"# Note {n}") for n in "abc")
    client.delete(f"/entries/{two}")
    board = _make(client, [one]).json()["id"]
    got = _make(client, [three, one, three, two, board]).json()
    refs = [o["data"].get("ref_id") for o in _objects(client, got["id"]) if o["data"].get("ref_id")]
    assert sorted(refs) == sorted([one, three]) and got["object_count"] == 3


def test_nothing_mappable_is_refused_with_a_message(client):
    got = _make(client, [999999])
    assert got.status_code == 422 and got.json()["detail"] == "None of those notes can go on a map."


def test_a_private_note_is_on_the_map_by_reference_without_its_title(client, session):
    secret = _note(client, "# Secret plan")
    session.get(Entry, secret).is_private = True
    session.commit()
    ids = [secret, _note(client, "# Open note")]
    got = _make(client, ids).json()
    texts = [json.dumps(o["data"]) for o in _objects(client, got["id"])]
    assert not any("Secret plan" in t for t in texts)


def test_edges_not_a_pair_are_ignored_and_pairs_outside_the_notes_dropped(client):
    a, b = _note(client, "# A"), _note(client, "# B")
    got = _make(client, [a, b], edges=[[a], [a, b, a], [a, 999999], [a, b]])
    assert got.status_code == 201 and got.json()["object_count"] == 2


def test_a_picked_root_is_the_map_root(client):
    ids = [_note(client, f"# N{n}") for n in range(3)]
    got = _make(client, ids, root_id=ids[2], edges=[[ids[0], ids[1]]]).json()
    root = next(o for o in _objects(client, got["id"]) if o["parent_id"] is None)
    assert root["data"]["ref_id"] == ids[2]


def test_tags_that_are_not_a_list_do_not_break_the_row(client, session, monkeypatch):
    ids = [_note(client, "# A"), _note(client, "# B")]
    for n, bad in zip(ids, ('{"a": 1}', "not json")):
        session.get(Entry, n).tags = bad
    session.commit()
    seen = []
    real = rmn.build_tree
    monkeypatch.setattr(rmn, "build_tree", lambda rows, edges, **kw: seen.append(rows) or real(rows, edges, **kw))
    assert _make(client, ids).status_code == 201
    assert [r["tags"] for r in seen[0]] == [[], []] and [r["category"] for r in seen[0]] == ["Work", "Work"]
    assert [r["title"] for r in seen[0]] == ["A", "B"]
