"""Bookmarks, goals and contacts go to the bin like the rest (L-general-3330, 2026-12-22): they were deleted for good, and
only the toast's Undo made a copy, with a new id and without what hung on it."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import func, select

from tessellate.core.database import (
    Bookmark, Contact, ContactInteraction, EntryBookmark, Goal, GoalItem, GoalNote, utcnow,
)
from tessellate.entry import bin as other_bin
from tessellate.entry import folder_files
from tessellate.entry import kept_bin
from tessellate.repo import goal_notes
from tests._clock import SUITE_NOW, pin_clock

MADE = {
    "bookmark": ("/bookmarks", {"url": "https://example.org/seeds", "title": "Zinnia seeds", "note": "Order in March"}),
    "goal": ("/goals", {"title": "Zinnia border", "items": [{"text": "Dig it over"}, {"text": "Sow", "done": True}]}),
    "contact": ("/contacts", {"name": "Zinnia Grower", "description": "At the market"}),
}
MODEL = {"bookmark": Bookmark, "goal": Goal, "contact": Contact}


def _ok(response) -> dict:
    assert response.status_code in (200, 201), response.text
    return response.json()
PURGE = {"bookmark": "/bookmarks/{}/purge", "goal": "/goals/{}/purge", "contact": "/contacts/{}/purge"}


def _make(client, kind: str) -> int:
    path, body = MADE[kind]
    return _ok(client.post(path, json=body))["id"]


def _note(client, words: str = "The bed by the gate") -> int:
    return _ok(client.post("/entries", json={"content": words}))["id"]


def _bin(client) -> dict:
    return {(i["subtype"], i["id"]): i for i in _ok(client.get("/library"))["items"] if i["kind"] == "archived"}


def _listed(client, kind: str) -> list[int]:
    answer = _ok(client.get(MADE[kind][0]))
    rows = answer if isinstance(answer, list) else next(v for v in answer.values() if isinstance(v, list))
    return [r["id"] for r in rows]


def _link(session, goal: int, note: int) -> None:
    goal_notes.link(session, goal, note)
    session.commit()


def _binned(session, kind: str) -> list:
    return kept_bin.binned(session, kind)


@pytest.mark.parametrize("kind", sorted(MADE))
def test_a_deleted_one_is_in_the_bin_by_name_and_nowhere_else_until_restored(client, kind):
    path, _ = MADE[kind]
    row = _make(client, kind)
    _ok(client.delete(f"{path}/{row}"))
    assert row not in _listed(client, kind)
    item = _bin(client)[(kind, row)]
    assert item["title"].startswith("Zinnia") and item["detail"] == f"a {kind}, in the bin"
    gone = client.delete(f"{path}/{row}")
    assert gone.status_code == 404
    assert "is in the bin. Restore it first." in str(gone.json()["detail"])
    _ok(client.post(f"/bin/{kind}/{row}/restore"))
    assert row in _listed(client, kind) and (kind, row) not in _bin(client)


#: A contact is not in the word index: Find anything asks the contact list itself.
@pytest.mark.parametrize("kind", ["bookmark", "goal"])
def test_find_anything_loses_it_with_the_bin_and_has_it_again_after(client, kind):
    path, _ = MADE[kind]
    row = _make(client, kind)

    def hits() -> bool:
        found = _ok(client.get("/search", params={"q": "zinnia", "kind": kind}))["hits"]
        return any(h.get("kind") == kind for h in found)

    assert hits()
    _ok(client.delete(f"{path}/{row}"))
    assert not hits()
    _ok(client.post(f"/bin/{kind}/{row}/restore"))
    assert hits()


def test_a_bookmark_comes_back_on_its_note(client, session):
    row, note = _make(client, "bookmark"), _note(client)
    _ok(client.post(f"/entries/{note}/bookmarks", json={"bookmark_id": row}))
    _ok(client.delete(f"/bookmarks/{row}"))
    assert _ok(client.get(f"/entries/{note}/bookmarks")) in ([], {"items": []})
    _ok(client.post(f"/bin/bookmark/{row}/restore"))
    assert str(row) in str(_ok(client.get(f"/entries/{note}/bookmarks")))


def test_a_goal_comes_back_whole_and_an_old_undo_makes_no_second_one(client, session):
    row, note = _make(client, "goal"), _note(client)
    _link(session, row, note)
    before = next(g for g in _ok(client.get("/goals"))["goals"] if g["id"] == row)
    gone = _ok(client.delete(f"/goals/{row}"))
    made = _ok(client.post("/goals", json=gone))
    assert made["id"] == row
    after = [g for g in _ok(client.get("/goals"))["goals"]]
    assert after == [before]


def test_a_contact_comes_back_with_its_log_and_gives_way_to_one_made_since(client, session):
    row = _make(client, "contact")
    _ok(client.post(f"/contacts/{row}/interactions", json={"text": "Rang about bulbs", "at": "2026-05-01T10:00:00"}))
    person = _ok(client.get(f"/contacts/{row}"))["entity_id"]
    _ok(client.delete(f"/contacts/{row}"))
    since = _make(client, "contact")
    _ok(client.post(f"/bin/contact/{row}/restore"))
    old, new = _ok(client.get(f"/contacts/{row}")), _ok(client.get(f"/contacts/{since}"))
    assert [i["text"] for i in old["log"]] == ["Rang about bulbs"]
    assert (old["entity_id"], new["entity_id"]) == (None, person)


def test_undoing_a_contact_just_made_leaves_nothing_in_the_bin(client):
    row = _make(client, "contact")
    _ok(client.delete(f"/contacts/{row}?unmade=true"))
    assert (("contact", row)) not in _bin(client)


@pytest.mark.parametrize("kind", sorted(MADE))
def test_only_one_in_the_bin_is_deleted_for_good_and_what_hung_on_it_goes(client, session, kind):
    path, _ = MADE[kind]
    row, note = _make(client, kind), _note(client)
    if kind == "bookmark":
        _ok(client.post(f"/entries/{note}/bookmarks", json={"bookmark_id": row}))
    elif kind == "goal":
        _link(session, row, note)
    else:
        _ok(client.post(f"/contacts/{row}/interactions", json={"text": "Rang", "note_ids": [note]}))
    refused = client.delete(PURGE[kind].format(row))
    assert refused.status_code == 409
    _ok(client.delete(f"{path}/{row}"))
    _ok(client.delete(PURGE[kind].format(row)))
    again = client.delete(PURGE[kind].format(row))
    assert again.status_code == 404
    session.expire_all()
    with other_bin.including_binned(session):
        for model in (MODEL[kind], EntryBookmark, GoalItem, GoalNote, ContactInteraction):
            assert session.scalar(select(func.count()).select_from(model)) == 0, model
    assert _ok(client.get(f"/entries/{note}"))["id"] == note


def test_emptying_the_bin_and_its_thirty_days_take_all_three(client, session, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    rows = {kind: _make(client, kind) for kind in MADE}
    for kind, row in rows.items():
        _ok(client.delete(f"{MADE[kind][0]}/{row}"))
    assert kept_bin.purge_expired(session, 30) == 0
    for kind in ("goal", "contact"):
        _binned(session, kind)[0].deleted_at = utcnow() - timedelta(days=31)
    session.commit()
    assert kept_bin.purge_expired(session, 30) == 2
    assert [len(_binned(session, kind)) for kind in ("bookmark", "goal", "contact")] == [1, 0, 0]
    assert _ok(client.post("/recycle-bin/empty"))["removed"] == 1
    session.expire_all()
    assert _binned(session, "bookmark") == []


def test_atlas_undo_of_a_goal_it_deleted_brings_back_the_same_one(client, session):
    from tessellate.ai.tools.tool_goals import EDIT_GOALS

    row = _make(client, "goal")
    done = EDIT_GOALS.handler(session, {"action": "delete", "goal": str(row)})
    assert ("goal", row) in _bin(client)
    back = EDIT_GOALS.handler(session, done["undo"]["arguments"])
    assert back["id"] == row and ("goal", row) not in _bin(client)


def test_a_bookmark_in_the_bin_leaves_with_the_folder_and_comes_back_binned_once(client, session):
    """The folder export keeps the bin; read back into the same notebook it is not a second, live bookmark."""
    from tests.test_content_protocol import _folder_export

    row = _make(client, "bookmark")
    _ok(client.delete(f"/bookmarks/{row}"))
    folder, _index = _folder_export(session)
    import json

    links = json.loads(folder.read(folder_files.BOOKMARKS))
    assert [(link["title"], bool(link["deleted_at"])) for link in links] == [("Zinnia seeds", True)]


def test_a_note_whose_only_link_is_in_the_bin_is_not_marked_as_referenced(client, session):
    from tessellate.repo import graph_layers

    row, note = _make(client, "bookmark"), _note(client)
    _ok(client.post(f"/entries/{note}/bookmarks", json={"bookmark_id": row}))
    assert note in graph_layers.referenced_note_ids(session)
    _ok(client.delete(f"/bookmarks/{row}"))
    session.expire_all()
    assert note not in graph_layers.referenced_note_ids(session)


def test_a_private_contact_in_the_bin_says_no_name_while_locked(client):
    """The bin lists it as the contact list does, and Restore needs no key."""
    from tessellate.core import crypto, vault

    row = _make(client, "contact")
    vault.set_key(crypto.new_dek())
    _ok(client.post(f"/contacts/{row}/privacy", json={"private": True}))
    _ok(client.delete(f"/contacts/{row}"))
    assert _bin(client)[("contact", row)]["title"] == "Zinnia Grower"
    vault.close()
    locked = _bin(client)[("contact", row)]
    assert "Zinnia" not in str(locked), locked
    _ok(client.post(f"/bin/contact/{row}/restore"))
    assert (("contact", row)) not in _bin(client)
