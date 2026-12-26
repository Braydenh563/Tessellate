"""Look inside a backup lists the whole of it, and says all its words (L-general-4799).

It listed notes, documents, pictures and recordings with their first words only: a board that was only
different, and chats, links, contacts, goals and loose reminders came back with the whole backup or not at
all. Each test is a round trip through the app's own routes, undo included.
"""

from __future__ import annotations

import json

import pytest

from tests.test_backup_inside_1222 import _back_up, _bring, _inside, _note, _purge, _row


def _ok(answer) -> dict:
    assert answer.status_code in (200, 201), answer.text
    return answer.json()


def _kinds(client, name: str) -> list[tuple[str, str]]:
    return [(row["kind"], row["why"]) for row in _inside(client, name)["items"]]


def test_a_row_carries_all_its_words_for_the_search_and_read(client):
    text = "the fern\n\n" + "water it weekly. " * 40 + "Never in July."
    lost = _note(client, text)
    name = _back_up(client)
    _purge(client, lost["id"])
    row = _row(client, name, "the fern")
    assert "Never in July." not in row["snippet"] and row["words"] == text


def test_what_is_listed_stays_under_a_size_and_the_rest_is_counted(client, monkeypatch):
    from tessellate.entry import backup_inside

    made = [_note(client, f"note {n}\n\n{'x' * 100}") for n in range(3)]
    name = _back_up(client)
    for note in made:
        _purge(client, note["id"])
    monkeypatch.setattr(backup_inside, "MOST_WORDS", 250)
    seen = _inside(client, name)
    assert len(seen["items"]) == 2 and seen["more"] == 1


def test_a_chat_that_is_gone_comes_back_with_its_turns(client):
    from tessellate.core import deps
    from tessellate.core.database import Conversation

    note = _note(client, "the fern")
    with deps.get_db().session() as session:
        chat = Conversation(title="Watering", messages=json.dumps([{"question": "how often", "answer": "weekly", "note_ids": [note["id"]]}]))
        session.add(chat)
        session.commit()
        chat_id = chat.id
    name = _back_up(client)
    assert _kinds(client, name) == []
    _ok(client.delete(f"/conversations/{chat_id}"))
    row = _row(client, name, "Watering")
    assert (row["kind"], row["why"]) == ("chat", "gone") and "weekly" in row["words"] and "how often" in row["words"]
    [back] = _bring(client, name, row)["items"]
    chat = _ok(client.get(f"/conversations/{back['id']}"))
    assert "weekly" in json.dumps(chat) and _kinds(client, name) == []


def _gone(client, at: str, row_id: int) -> None:
    """Deleted, and deleted from the bin too: only the backup has it."""
    _ok(client.delete(f"/{at}/{row_id}"))
    _ok(client.delete(f"/{at}/{row_id}/purge"))


@pytest.mark.parametrize(("at", "made", "name"), [("bookmarks", {"url": "https://example.org/fern", "title": "Fern care"}, "Fern care"),
                                                 ("contacts", {"name": "Ana Lima"}, "Ana Lima"), ("goals", {"title": "Walk the coast"}, "Walk the coast")])
def test_one_still_in_the_bin_comes_out_of_it_under_its_own_number(client, at, made, name):
    row = _ok(client.post(f"/{at}", json=made))
    backup = _back_up(client)
    _ok(client.delete(f"/{at}/{row['id']}"))
    held = _row(client, backup, name)
    assert held["why"] == "bin"
    [done] = _bring(client, backup, held)["items"]
    assert done["id"] == row["id"] and _kinds(client, backup) == []


def test_a_link_comes_back_on_its_note_and_a_changed_one_gets_its_old_words(client):
    note = _note(client, "the fern")
    link = _ok(client.post("/bookmarks", json={"url": "https://example.org/fern", "title": "Fern care", "tags": ["plants"]}))
    _ok(client.post(f"/entries/{note['id']}/bookmarks", json={"bookmark_id": link["id"]}))
    other = _ok(client.post("/bookmarks", json={"url": "https://example.org/moss", "title": "Moss"}))
    name = _back_up(client)
    _gone(client, "bookmarks", link["id"])
    _ok(client.put(f"/bookmarks/{other['id']}", json={"title": "Moss, wrong"}))
    gone, changed = _row(client, name, "Fern care"), _row(client, name, "Moss")
    assert (gone["kind"], gone["why"], changed["why"]) == ("bookmark", "gone", "changed")
    done = _bring(client, name, gone, changed)["items"]
    shelf = {row["title"]: row for row in client.get("/bookmarks").json()}
    assert set(shelf) == {"Fern care", "Moss"} and shelf["Fern care"]["tags"] == ["plants"]
    attached = _ok(client.get(f"/entries/{note['id']}/bookmarks"))
    assert "https://example.org/fern" in json.dumps(attached)
    was = next(one for one in done if one["why"] == "changed")["was"]
    _ok(client.put(f"/bookmarks/{other['id']}", json=was))
    assert _kinds(client, name) == [("bookmark", "changed")], "the undo is the old words sent back"


def test_a_contact_comes_back_with_its_log_and_a_changed_one_keeps_what_it_gained(client):
    note = _note(client, "met Ana about the fern")
    ana = _ok(client.post("/contacts", json={"name": "Ana Lima", "details": [{"kind": "phone", "label": "", "value": "555 0101"}]}))
    _ok(client.post(f"/contacts/{ana['id']}/interactions", json={"text": "tea in the garden", "note_ids": [note["id"]]}))
    ben = _ok(client.post("/contacts", json={"name": "Ben Ode", "description": "plumber"}))
    _ok(client.post(f"/contacts/{ben['id']}/interactions", json={"text": "fixed the tap"}))
    log = _ok(client.get(f"/contacts/{ben['id']}"))["log"]
    name = _back_up(client)
    assert _kinds(client, name) == []

    _gone(client, "contacts", ana["id"])
    _ok(client.patch(f"/contacts/{ben['id']}", json={"description": "painter"}))
    _ok(client.delete(f"/contacts/{ben['id']}/interactions/{log[0]['id']}"))
    _ok(client.post(f"/contacts/{ben['id']}/interactions", json={"text": "called on Friday"}))
    gone, changed = _row(client, name, "Ana Lima"), _row(client, name, "Ben Ode")
    assert (gone["why"], changed["why"]) == ("gone", "changed")
    assert "555 0101" in gone["words"] and "tea in the garden" in gone["words"]

    done = {one["why"]: one for one in _bring(client, name, gone, changed)["items"]}
    ana = _ok(client.get(f"/contacts/{done['gone']['id']}"))
    assert [i["text"] for i in ana["log"]] == ["tea in the garden"] and ana["entity_id"]
    assert note["id"] in [n["id"] for n in ana["log"][0]["notes"]]
    ben = _ok(client.get(f"/contacts/{ben['id']}"))
    assert ben["description"] == "plumber" and {i["text"] for i in ben["log"]} == {"fixed the tap", "called on Friday"}
    assert done["changed"]["was"]["description"] == "painter" and len(done["changed"]["log"]) == 1
    assert _kinds(client, name) == []


def test_a_goal_comes_back_whole_and_ticks_since_are_not_a_difference(client):
    goal = _ok(client.post("/goals", json={"title": "Walk the coast", "items": [{"text": "buy boots"}, {"text": "book the hut"}]}))
    shop = _ok(client.post("/goals", json={"title": "Groceries", "kind": "list", "items": [{"text": "milk"}, {"text": "eggs"}]}))
    name = _back_up(client)
    _ok(client.patch(f"/goals/{shop['id']}/items/{shop['items'][0]['id']}", json={"done": True}))
    assert _kinds(client, name) == []
    _ok(client.delete(f"/goals/{shop['id']}/items/{shop['items'][1]['id']}"))
    _gone(client, "goals", goal["id"])
    gone, changed = _row(client, name, "Walk the coast"), _row(client, name, "Groceries")
    assert (gone["kind"], gone["why"], changed["kind"], changed["why"]) == ("goal", "gone", "list", "changed")
    assert "buy boots" in gone["words"]
    _bring(client, name, gone, changed)
    here = {g["title"]: g for g in client.get("/goals").json()["goals"]}
    assert [i["text"] for i in here["Walk the coast"]["items"]] == ["buy boots", "book the hut"]
    assert here["Walk the coast"]["id"] == goal["id"]
    assert {(i["text"], i["done"]) for i in here["Groceries"]["items"]} == {("milk", True), ("eggs", False)}
    assert _kinds(client, name) == []


def test_a_reminder_on_no_note_comes_out_of_the_bin_or_back_from_nowhere(client):
    due = "2031-05-01T09:00:00Z"
    one = _ok(client.post("/reminders", json={"text": "water the fern", "due_at": due}))
    two = _ok(client.post("/reminders", json={"text": "turn the compost", "due_at": due}))
    three = _ok(client.post("/reminders", json={"text": "order seeds", "due_at": due}))
    name = _back_up(client)
    for made in (one, two):
        _ok(client.delete(f"/reminders/{made['id']}"))
    _ok(client.delete(f"/reminders/{two['id']}/purge"))
    _ok(client.put(f"/reminders/{three['id']}", json={"text": "order nothing"}))
    rows = [_row(client, name, title) for title in ("water the fern", "turn the compost", "order")]
    assert [row["why"] for row in rows] == ["bin", "gone", "changed"]
    _bring(client, name, *rows)
    texts = {row["text"] for row in client.get("/reminders").json()}
    assert texts == {"water the fern", "turn the compost", "order seeds"} and _kinds(client, name) == []


def test_a_notes_own_reminder_is_not_listed_beside_its_note(client):
    note = _note(client, "the fern")
    _ok(client.post("/reminders", json={"text": "water", "due_at": "2031-05-01T09:00:00Z", "entry_id": note["id"]}))
    name = _back_up(client)
    _purge(client, note["id"])
    assert _kinds(client, name) == [("note", "gone")]


def test_a_board_that_shows_something_else_gets_its_canvas_back_and_its_history_undoes_it(client):
    board = _ok(client.post("/whiteboard/boards", json={"name": "Garden plan"}))
    where = board["id"]
    text = _ok(client.post("/whiteboard/objects", json={"board_id": where, "kind": "text", "data": {"content": "beds by the wall"}, "x": 10, "y": 10}))
    gone = _ok(client.post("/whiteboard/objects", json={"board_id": where, "kind": "text", "data": {"content": "the old pond"}, "x": 90, "y": 10}))
    name = _back_up(client)
    assert _kinds(client, name) == []
    _ok(client.put(f"/whiteboard/objects/{text['id']}", json={"board_id": where, "kind": "text", "data": {"content": "beds by the gate"}, "x": 10, "y": 10}))
    client.delete(f"/whiteboard/objects/{gone['id']}")

    row = _row(client, name, "Garden plan")
    assert (row["kind"], row["why"]) == ("board", "changed") and "the old pond" in row["words"]

    def said() -> set[str]:
        return {o["data"]["content"] for o in _ok(client.get("/whiteboard/", params={"board_id": where}))["objects"]}

    [done] = _bring(client, name, row)["items"]
    assert said() == {"beds by the wall", "the old pond"} and _kinds(client, name) == []
    _ok(client.post(f"/whiteboard/history/{done['canvas']}/restore", params={"board_id": where}, json={}))
    assert said() == {"beds by the gate"}


def test_a_board_brought_back_whole_is_not_different_for_its_new_ids(client):
    board = _ok(client.post("/whiteboard/boards", json={"name": "Garden plan"}))
    ends = [_ok(client.post("/whiteboard/objects", json={"board_id": board["id"], "kind": "text", "data": {"content": words}, "x": x, "y": 0}))
            for words, x in (("beds", 0), ("shed", 300))]
    link = {"type": "link-arrow", "sourceId": ends[0]["id"], "sourceKind": "object", "targetId": ends[1]["id"], "targetKind": "object"}
    _ok(client.post("/whiteboard/sketches", json={"board_id": board["id"], "data": json.dumps(link), "x": 0, "y": 0}))
    name = _back_up(client)
    _purge(client, board["id"])
    _bring(client, name, _row(client, name, "Garden plan"))
    assert _kinds(client, name) == []


def test_the_sheet_searches_every_word_reads_a_row_whole_and_names_every_kind():
    from tests._app_js import frontend_text

    sheet, backups = frontend_text("app-import.js"), frontend_text("settings-backups.js")
    assert "row.words || row.snippet" in sheet and "renderMarkdown(whole, row.words)" in sheet
    assert 'find: "Search this backup"' in backups
    from tessellate.entry import backup_rows

    names = backups.split("const KIND = {", 1)[1].split("};", 1)[0]
    routes = backups.split("const ROUTE = {", 1)[1].split("};", 1)[0]
    for kind in ("note", "board", "document", "picture", "recording", *backup_rows.KINDS):
        assert f"{kind}:" in names and f"{kind}:" in routes, kind


def test_a_goals_undo_is_the_whole_goal_sent_back(client):
    shop = _ok(client.post("/goals", json={"title": "Groceries", "kind": "list", "items": [{"text": "milk"}, {"text": "eggs"}]}))
    name = _back_up(client)
    _ok(client.delete(f"/goals/{shop['id']}/items/{shop['items'][1]['id']}"))
    _ok(client.patch(f"/goals/{shop['id']}", json={"title": "Food"}))
    [done] = _bring(client, name, _row(client, name, "Groceries"))["items"]
    _ok(client.delete(f"/goals/{done['id']}"))
    _ok(client.post("/goals", json=done["was"]))
    [goal] = client.get("/goals").json()["goals"]
    assert (goal["id"], goal["title"], [i["text"] for i in goal["items"]]) == (shop["id"], "Food", ["milk"])


def _links_of(client, contact_id: int) -> list[tuple[str, str]]:
    return [(r["name"], r["label"]) for r in _ok(client.get(f"/contacts/{contact_id}"))["relations"]]


def test_a_contacts_links_come_back_with_it_and_undo_takes_them_off(client):
    ada, ben, cy = (_ok(client.post("/contacts", json={"name": name})) for name in ("Ada Low", "Ben Ode", "Cy Rees"))
    at, friend = ada["id"], ben["id"]
    _ok(client.post(f"/contacts/{at}/relations", json={"other_id": friend, "kind": "manager"}))
    _ok(client.post(f"/contacts/{at}/relations", json={"other_id": cy["id"], "kind": "friend"}))
    name = _back_up(client)
    link = next(r["relation_id"] for r in _ok(client.get(f"/contacts/{at}"))["relations"] if r["name"] == "Cy Rees")
    _ok(client.delete(f"/contacts/{at}/relations/{link}"))
    _gone(client, "contacts", friend)
    gone, changed = _row(client, name, "Ben Ode"), _row(client, name, "Ada Low")
    assert (gone["why"], changed["why"]) == ("gone", "changed") and "Manager: Ben Ode" in changed["words"]

    done = {one["why"]: one for one in _bring(client, name, gone, changed)["items"]}
    assert _links_of(client, at) == [("Ben Ode", "Manager"), ("Cy Rees", "Friend")]
    assert _kinds(client, name) == []
    made = done["changed"]["relations"] + done["gone"]["relations"]
    assert len(made) == 2
    for relation in done["changed"]["relations"]:
        _ok(client.delete(f"/contacts/{at}/relations/{relation}"))
    for relation in done["gone"]["relations"]:
        _ok(client.delete(f"/contacts/{at}/relations/{relation}"))
    assert _links_of(client, at) == []
