"""The chat sidebar's folders (L-chat-300): make (empty, or holding chats), rename, delete with or without the chats."""

from __future__ import annotations


def _chat(client, question: str) -> dict:
    return client.post("/conversations", json={"question": question, "answer": "Fine."}).json()


def _names(client) -> dict:
    return {f["name"]: f["count"] for f in client.get("/chat-folders").json()["folders"]}


def test_an_empty_folder_is_kept_and_listed(client):
    made = client.post("/chat-folders", json={"name": "  Trips  "})
    assert made.status_code == 201
    assert made.json()["name"] == "Trips"
    assert _names(client) == {"Trips": 0}


def test_dragging_one_chat_onto_another_makes_a_numbered_folder_holding_both(client):
    a, b = _chat(client, "Paris"), _chat(client, "Rome")
    first = client.post("/chat-folders", json={"chat_ids": [a["id"], b["id"]], "unique": True}).json()
    assert first["name"] == "New folder"
    second = client.post("/chat-folders", json={"unique": True}).json()
    assert second["name"] == "New folder 2"
    assert _names(client) == {"New folder": 2, "New folder 2": 0}
    assert {c["folder"] for c in client.get("/conversations").json()} == {"New folder"}


def test_filing_into_a_named_folder_keeps_the_chats_place_by_date(client):
    a = _chat(client, "Paris")
    before = client.get(f"/conversations/{a['id']}").json()["updated_at"]
    client.post("/chat-folders", json={"name": "Trips", "chat_ids": [a["id"]]})
    assert client.get(f"/conversations/{a['id']}").json()["updated_at"] == before


def test_rename_moves_the_chats_and_refuses_a_taken_name(client):
    a = _chat(client, "Paris")
    client.post("/chat-folders", json={"name": "Trips", "chat_ids": [a["id"]]})
    client.post("/chat-folders", json={"name": "Work"})
    taken = client.post("/chat-folders/rename", json={"name": "Trips", "to": "work"})
    assert taken.status_code == 409
    said = client.post("/chat-folders/rename", json={"name": "Trips", "to": " "})
    assert said.status_code == 422
    said = client.post("/chat-folders/rename", json={"name": "Nope", "to": "X"})
    assert said.status_code == 404
    done = client.post("/chat-folders/rename", json={"name": "Trips", "to": "Holidays"})
    assert done.status_code == 200
    assert _names(client) == {"Holidays": 1, "Work": 0}
    assert client.get(f"/conversations/{a['id']}").json()["folder"] == "Holidays"


def test_delete_folder_only_takes_the_chats_out_and_keeps_them(client):
    a, b = _chat(client, "Paris"), _chat(client, "Rome")
    client.post("/chat-folders", json={"name": "Trips", "chat_ids": [a["id"], b["id"]]})
    out = client.post("/chat-folders/delete", json={"name": "Trips", "chats": "keep"}).json()
    assert sorted(out["moved"]) == sorted([a["id"], b["id"]])
    assert out["restore"] == []
    assert _names(client) == {}
    assert {c["folder"] for c in client.get("/conversations").json()} == {""}


def test_delete_with_chats_removes_them_and_hands_back_rows_that_restore(client):
    a, b = _chat(client, "Paris"), _chat(client, "Rome")
    keep = _chat(client, "Elsewhere")
    client.post("/chat-folders", json={"name": "Trips", "chat_ids": [a["id"], b["id"]]})
    out = client.post("/chat-folders/delete", json={"name": "Trips", "chats": "delete"}).json()
    assert len(out["restore"]) == 2
    assert [c["id"] for c in client.get("/conversations").json()] == [keep["id"]]
    for row in out["restore"]:
        said = client.post("/conversations/restore", json=row)
        assert said.status_code == 201
    assert _names(client) == {"Trips": 2}


def test_delete_with_chats_leaves_an_archived_chat_alone(client):
    a = _chat(client, "Paris")
    client.post("/chat-folders", json={"name": "Trips", "chat_ids": [a["id"]]})
    client.put(f"/conversations/{a['id']}/archive")
    out = client.post("/chat-folders/delete", json={"name": "Trips", "chats": "delete"}).json()
    assert out["restore"] == [] and out["moved"] == [a["id"]]
    assert client.get(f"/conversations/{a['id']}").status_code == 200


def test_deleting_a_folder_that_is_not_there_is_404(client):
    said = client.post("/chat-folders/delete", json={"name": "Nope"})
    assert said.status_code == 404
