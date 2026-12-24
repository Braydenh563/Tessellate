"""What points at a goal, a reminder, a recording, a bookmark or a contact, and a link written with an address in the app
rather than a name (L-general-3332, 2026-12-22)."""

from __future__ import annotations

from datetime import datetime

import pytest

from tests._clock import pin_clock

NOW = datetime(2026, 12, 22, 9)


@pytest.fixture(autouse=True)
def _at_now(monkeypatch):
    """The dates below are read from `NOW` in every test: a reminder due 24 December was refused as past from that day."""
    pin_clock(monkeypatch, NOW)


def _ok(response) -> dict:
    assert response.status_code in (200, 201), response.text
    return response.json()


def _note(client, words: str, **extra) -> int:
    return _ok(client.post("/entries", json={"content": words, **extra}))["id"]


def _document(client, words: str, title: str = "Sheet") -> int:
    return _ok(client.post("/documents", json={"title": title, "content": words}))["id"]


def _map(client, name: str, address: str) -> int:
    board = _ok(client.post("/whiteboard/boards", json={"name": name, "type": "map", "layout": "tree-right"}))["id"]
    data = {"content": "Run", "link": address}
    _ok(client.post("/whiteboard/objects", json={"kind": "topic", "board_id": board, "x": 0, "y": 0, "width": 160, "height": 60, "data": data}))
    return board


def _goal(client) -> int:
    return _ok(client.post("/goals", json={"title": "Run a marathon"}))["id"]


def _reminder(client, words: str = "Call the dentist") -> int:
    return _ok(client.post("/reminders", json={"text": words, "due_at": "2026-12-24T09:00:00"}))["id"]


def _recording(client) -> int:
    return _ok(client.post("/recordings", json={"title": "Sync call"}))["id"]


def _bookmark(client) -> int:
    return _ok(client.post("/bookmarks", json={"url": "https://example.org/a", "title": "A page"}))["id"]


def _contact(client) -> int:
    return _ok(client.post("/contacts", json={"name": "Ada Byron"}))["id"]


KINDS = {
    "goal": (_goal, "#/notes/goals/{}", "/references/goal/{}", "items"),
    "reminder": (_reminder, "#/reminders/{}", "/references/reminder/{}", "items"),
    "recording": (_recording, "#/library/recording/{}", "/references/recording/{}", "items"),
    "bookmark": (_bookmark, "#/library/links/{}", "/bookmarks/{}/named-in", "items"),
    "contact": (_contact, "#/library/contacts/{}", "/contacts/{}", "mentioned_in"),
}


def _pointing(client, kind: str, row: int) -> list[tuple[str, int]]:
    _, _, path, key = KINDS[kind]
    return [(r["kind"], r["id"]) for r in _ok(client.get(path.format(row)))[key]]


@pytest.mark.parametrize("kind", sorted(KINDS))
def test_everything_that_holds_its_address_points_at_it(client, kind):
    make, address = KINDS[kind][:2]
    row = make(client)
    here = address.format(row)
    note = _note(client, f"See [the plan]({here}) first")
    document = _document(client, f"- [the plan](http://localhost:8000/{here})")
    board = _map(client, "Season", here)
    reminder = _reminder(client, f"Read [the plan]({here})")
    #: Another thing of the kind, whose number starts with this one's.
    _note(client, f"Not [this one]({here}7)")
    binned = _note(client, f"Gone: [the plan]({here})")
    _ok(client.delete(f"/entries/{binned}"))
    assert sorted(_pointing(client, kind, row)) == sorted([("note", note), ("document", document), ("map", board), ("reminder", reminder)])


@pytest.mark.parametrize("kind", ["goal", "reminder", "recording"])
def test_a_thing_nothing_points_at_and_one_that_is_gone(client, kind):
    row = KINDS[kind][0](client)
    assert _pointing(client, kind, row) == []
    missing = client.get(f"/references/{kind}/999")
    assert missing.status_code == 404
    assert client.get("/references/note/1").status_code == 422


def test_a_reminder_does_not_point_at_itself_and_its_goal_does(client, session):
    from tessellate.core.database import GoalItem

    goal = _ok(client.post("/goals", json={"title": "Teeth", "items": [{"text": "Dentist"}]}))
    row = _reminder(client, "Call [here](#/reminders/1)")
    session.get(GoalItem, goal["items"][0]["id"]).reminder_id = row
    session.commit()
    assert _pointing(client, "reminder", row) == [("goal", goal["id"])]


def test_a_recording_is_pointed_at_by_its_title_and_the_note_it_is_in(client, session):
    from tessellate.core.database import Recording

    row = _recording(client)
    home, shown = _note(client, "Monday"), _note(client, "Listen: ![[Sync call]] and [[sync call|again]]")
    _note(client, "Only in code `![[Sync call]]`, and ![[Sync call 2]]")
    session.get(Recording, row).entry_id = home
    session.commit()
    document = _document(client, "![[Sync call]]")
    assert _pointing(client, "recording", row) == [("note", home), ("note", shown), ("document", document)]
    _note(client, "Sync call\nnotes of it")
    assert _pointing(client, "recording", row) == [("note", home)], "a note of that name answers to it first"


def test_a_note_linked_by_its_address_has_a_backlink(client):
    target = _note(client, "The roof quote")
    by_note = _note(client, f"Chase [the builder](#/notes/{target}) on Monday")
    both = _document(client, f"The roof quote is [here](#/notes/{target}).")
    board = _map(client, "House", f"#/notes/{target}")
    _note(client, f"Not #/notes/{target}9 and [itself](#/notes/goals/{target})")
    rows = _ok(client.get(f"/entries/{target}/references"))["items"]
    assert sorted((r["kind"], r["id"], r["how"]) for r in rows) == sorted(
        [("note", by_note, "links to it"), ("document", both, "links to it"), ("map", board, "links to it")]
    )
    back = _ok(client.get(f"/entries/{target}/backlinks"))
    assert {(r["kind"], r["id"]) for r in back["links"]} == {("note", by_note), ("document", both)} and back["mentions"] == []
    row = next(r for r in back["links"] if r["id"] == by_note and r["kind"] == "note")
    assert row["context"][row["hit_start"] : row["hit_end"]] == f"[the builder](#/notes/{target})"
    joined = _ok(client.get(f"/entries/{target}/connections"))
    assert [(r["id"], r["reason"]) for r in joined["incoming"]] == [(by_note, "Links to it")]


def test_a_document_linked_by_its_address_has_a_backlink(client):
    document = _document(client, "words", title="Roadmap")
    note = _note(client, f"Next steps are [in the plan](http://localhost/#/docs/{document}).")
    other = _document(client, f"See [it](#/docs/{document})", title="Other")
    body = _ok(client.get(f"/documents/{document}/backlinks"))
    assert {(r["kind"], r["id"]) for r in body["links"]} == {("note", note), ("document", other)}
    assert body["mentions"] == []
